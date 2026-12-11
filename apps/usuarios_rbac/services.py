"""TokenService: emisión, validación, uso y revocación de enlaces externos (RF06, RN04, RNF06)."""
import hashlib
import logging
import secrets
from datetime import timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.urls import reverse
from django.utils import timezone

from .models import TokenAcceso

logger = logging.getLogger(__name__)


class TokenInvalido(Exception):
    """El token no existe, expiró, ya fue usado, fue revocado o no corresponde al recurso."""

    def __init__(self, motivo, token=None):
        super().__init__(motivo)
        self.motivo = motivo
        self.token = token


def _hash(token_plano):
    return hashlib.sha256(token_plano.encode('utf-8')).hexdigest()


def generar_token(practica, supervisor, tipo, bitacora=None):
    """Crea un token criptográficamente seguro y devuelve (registro, token_en_texto_plano).

    El texto plano solo se usa para armar el enlace; en la base queda el hash.
    Los tokens anteriores aún vigentes para el mismo recurso quedan revocados.
    """
    anteriores = TokenAcceso.objects.filter(
        practica=practica, tipo=tipo, bitacora=bitacora, revocado=False, fecha_uso__isnull=True
    )
    anteriores.update(revocado=True)

    token_plano = secrets.token_urlsafe(32)
    ahora = timezone.now()
    registro = TokenAcceso.objects.create(
        practica=practica,
        bitacora=bitacora,
        supervisor_empresarial=supervisor,
        tipo=tipo,
        token_hash=_hash(token_plano),
        fecha_creacion=ahora,
        fecha_expiracion=ahora + timedelta(days=settings.SGP_TOKEN_VIGENCIA_DIAS),
    )
    return registro, token_plano


def validar_token(token_plano, tipo, *, id_bitacora=None, id_practica=None, bloquear=False):
    """Verifica identidad, vigencia, estado de uso y correspondencia con el recurso pedido.

    Lanza TokenInvalido si algo no cuadra. Con bloquear=True usa select_for_update
    (debe llamarse dentro de una transacción).
    """
    if bloquear:
        # Bloqueo solo de la fila del token (sin unir otras tablas)
        consulta = TokenAcceso.objects.select_for_update()
    else:
        consulta = TokenAcceso.objects.select_related('practica', 'bitacora', 'supervisor_empresarial')
    token = consulta.filter(token_hash=_hash(token_plano or '')).first()
    if token is None:
        raise TokenInvalido('inexistente')
    if token.tipo != tipo:
        raise TokenInvalido('tipo_incorrecto', token)
    # CP-12: el token solo sirve para el recurso con que fue emitido
    if id_bitacora is not None and token.bitacora_id != id_bitacora:
        raise TokenInvalido('recurso_no_autorizado', token)
    if id_practica is not None and token.practica_id != id_practica:
        raise TokenInvalido('recurso_no_autorizado', token)
    if token.revocado:
        raise TokenInvalido('revocado', token)
    if token.fecha_uso is not None:
        raise TokenInvalido('usado', token)
    if token.fecha_expiracion <= timezone.now():
        raise TokenInvalido('expirado', token)
    return token


def marcar_usado(token):
    """Invalida el token inmediatamente después de usarlo (evita ataques de repetición)."""
    token.fecha_uso = timezone.now()
    token.save(update_fields=['fecha_uso'])


def enlace_bitacora(id_bitacora, token_plano):
    ruta = reverse('externo:validar_bitacora', args=[id_bitacora, token_plano])
    return f'{settings.SGP_URL_SITIO}{ruta}'


def enlace_evaluacion(id_practica, token_plano):
    ruta = reverse('externo:evaluacion_laboral', args=[id_practica, token_plano])
    return f'{settings.SGP_URL_SITIO}{ruta}'


def enviar_correo(asunto, mensaje, destinatarios):
    """Envía el correo por Celery (con reintentos); si la cola no responde, lo envía directo."""
    destinatarios = [correo for correo in destinatarios if correo]
    if not destinatarios:
        return
    if settings.SGP_ENVIO_SINCRONO:
        send_mail(asunto, mensaje, settings.DEFAULT_FROM_EMAIL, destinatarios)
        return
    try:
        from .tasks import enviar_correo_tarea

        enviar_correo_tarea.delay(asunto, mensaje, destinatarios)
    except Exception:  # la cola no está disponible: no se bloquea el flujo
        logger.warning('Cola de tareas no disponible; el correo se envía en forma directa.')
        send_mail(asunto, mensaje, settings.DEFAULT_FROM_EMAIL, destinatarios)


def enviar_enlace_bitacora(bitacora, token_plano):
    practica = bitacora.practica
    supervisor = practica.supervisor_empresarial
    enlace = enlace_bitacora(bitacora.id_bitacora, token_plano)
    mensaje = (
        f'Estimado/a {supervisor.nombre_completo}:\n\n'
        f'El estudiante {practica.estudiante.nombre_completo} registró su bitácora del {bitacora.fecha:%d/%m/%Y} '
        f'({bitacora.horas_registradas} horas).\n\n'
        f'Revise y valide la bitácora en el siguiente enlace (válido por {settings.SGP_TOKEN_VIGENCIA_DIAS} días '
        f'y de un solo uso):\n{enlace}\n\n'
        'Sistema de Gestión de Prácticas - Instituto Técnico del Pacífico'
    )
    enviar_correo('SGP: bitácora pendiente de validación', mensaje, [supervisor.correo])


def enviar_enlace_evaluacion(practica, token_plano):
    supervisor = practica.supervisor_empresarial
    enlace = enlace_evaluacion(practica.id_practica, token_plano)
    mensaje = (
        f'Estimado/a {supervisor.nombre_completo}:\n\n'
        f'El estudiante {practica.estudiante.nombre_completo} completó las horas de su práctica.\n'
        f'Registre la evaluación de desempeño laboral en el siguiente enlace (válido por '
        f'{settings.SGP_TOKEN_VIGENCIA_DIAS} días y de un solo uso):\n{enlace}\n\n'
        'Sistema de Gestión de Prácticas - Instituto Técnico del Pacífico'
    )
    enviar_correo('SGP: evaluación de desempeño laboral', mensaje, [supervisor.correo])


def notificar_secretaria_token_rechazado(token):
    """Flujo 2 del informe: si el enlace expiró o ya fue usado, se avisa a Secretaría."""
    from .models import Rol, Usuario

    correos = list(
        Usuario.objects.filter(rol__nombre_rol=Rol.SECRETARIA, is_active=True).values_list('correo', flat=True)
    )
    mensaje = (
        f'Se intentó usar un enlace externo no válido (token {token.id_token}, '
        f'expediente {token.practica_id}, tipo {token.get_tipo_display()}).\n'
        'Revise el expediente y, si corresponde, reenvíe el enlace al Supervisor Empresarial.'
    )
    enviar_correo('SGP: intento de uso de enlace expirado o utilizado', mensaje, correos)
