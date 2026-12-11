"""BitacoraCalculationService: registro, corrección y validación externa de bitácoras.

Reglas: RN02 (solo se suman horas validadas, tope diario), RN04 (observación obligatoria al rechazar,
enlace de 8 días), RF06 (token de un solo uso), CP-11 (una bitácora por fecha).
"""
from datetime import datetime
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import F
from django.utils import timezone

from apps.alertas_dashboard.services import actor_supervisor, actor_usuario, registrar_evento
from apps.practicas.models import ExpedientePractica
from apps.usuarios_rbac import services as token_service
from apps.usuarios_rbac.models import TokenAcceso

from .models import BitacoraAsistencia

MENSAJE_DUPLICADA = 'Ya existe una bitácora registrada para esa fecha. No se puede registrar otra.'


def calcular_horas(hora_entrada, hora_salida):
    """Horas entre la entrada y la salida del mismo día."""
    hoy = timezone.localdate()
    diferencia = datetime.combine(hoy, hora_salida) - datetime.combine(hoy, hora_entrada)
    return Decimal(diferencia.total_seconds() / 3600).quantize(Decimal('0.01'))


def validar_datos_bitacora(expediente, fecha, hora_entrada, hora_salida, horas):
    errores = {}
    if fecha > timezone.localdate():
        errores['fecha'] = 'No se pueden registrar bitácoras de fechas futuras.'
    elif fecha < expediente.fecha_inicio_practica:
        errores['fecha'] = 'La fecha es anterior al inicio de la práctica.'
    elif expediente.fecha_termino_practica and fecha > expediente.fecha_termino_practica:
        errores['fecha'] = 'La fecha es posterior al término de la práctica.'
    if hora_entrada and hora_salida:
        if hora_salida <= hora_entrada:
            errores['hora_salida'] = 'La hora de salida debe ser posterior a la hora de entrada.'
        elif horas > calcular_horas(hora_entrada, hora_salida):
            errores['horas_registradas'] = 'Las horas no pueden superar el tiempo entre la entrada y la salida.'
    if horas <= 0 or horas > 24:
        errores['horas_registradas'] = 'Ingrese una cantidad de horas mayor a 0 y menor o igual a 24.'
    elif settings.SGP_TOPE_HORAS_DIARIAS and horas > Decimal(str(settings.SGP_TOPE_HORAS_DIARIAS)):
        errores['horas_registradas'] = f'Se excede el tope diario de {settings.SGP_TOPE_HORAS_DIARIAS} horas (RN02).'
    if errores:
        raise ValidationError(errores)


def _emitir_enlace(bitacora, actor, request=None):
    practica = bitacora.practica
    registro, token_plano = token_service.generar_token(
        practica, practica.supervisor_empresarial, TokenAcceso.TIPO_VALIDACION_BITACORA, bitacora=bitacora
    )
    registrar_evento(
        'TOKEN_GENERADO', actor=actor, practica=practica, bitacora=bitacora,
        detalle={'id_token': registro.id_token, 'tipo': registro.tipo,
                 'fecha_expiracion': registro.fecha_expiracion.isoformat()},
    )
    # El correo se envía cuando la transacción se confirma (si falla el guardado, no sale el enlace)
    transaction.on_commit(lambda: token_service.enviar_enlace_bitacora(bitacora, token_plano))
    return registro


@transaction.atomic
def registrar_bitacora(estudiante, datos, request=None):
    """Flujo del escenario 4.6 / CP-03: guarda la bitácora como "Pendiente" y envía el enlace."""
    expediente = (
        ExpedientePractica.objects.select_for_update()
        .filter(estudiante=estudiante, estado_practica__in=[ExpedientePractica.VALIDADA, ExpedientePractica.EN_CURSO])
        .first()
    )
    if expediente is None:
        raise ValidationError('No tiene una práctica en curso habilitada para registrar bitácoras.')
    validar_datos_bitacora(expediente, datos['fecha'], datos.get('hora_entrada'), datos.get('hora_salida'),
                           datos['horas_registradas'])
    if BitacoraAsistencia.objects.filter(practica=expediente, fecha=datos['fecha']).exists():
        raise ValidationError({'fecha': MENSAJE_DUPLICADA})
    try:
        with transaction.atomic():
            bitacora = BitacoraAsistencia.objects.create(
                practica=expediente,
                fecha=datos['fecha'],
                hora_entrada=datos.get('hora_entrada'),
                hora_salida=datos.get('hora_salida'),
                horas_registradas=datos['horas_registradas'],
                actividades_detalle=datos['actividades_detalle'],
                estado_validacion=BitacoraAsistencia.PENDIENTE,
            )
    except IntegrityError:  # dos envíos simultáneos de la misma fecha
        raise ValidationError({'fecha': MENSAJE_DUPLICADA})

    estado_anterior = expediente.estado_practica
    if estado_anterior == ExpedientePractica.VALIDADA:
        expediente.estado_practica = ExpedientePractica.EN_CURSO
        expediente.save(update_fields=['estado_practica'])

    actor = actor_usuario(estudiante, request)
    registrar_evento(
        'BITACORA_REGISTRADA', actor=actor, bitacora=bitacora,
        detalle={'estado_nuevo': BitacoraAsistencia.PENDIENTE, 'horas_registradas': float(bitacora.horas_registradas),
                 'estado_practica_anterior': estado_anterior, 'estado_practica_nuevo': expediente.estado_practica},
    )
    _emitir_enlace(bitacora, actor, request)
    return bitacora


@transaction.atomic
def corregir_bitacora(estudiante, id_bitacora, datos, request=None):
    """Una bitácora "Observada" puede corregirse y vuelve a "Pendiente" con un enlace nuevo.

    Las bitácoras "Pendiente" o "Aprobado" quedan bloqueadas (nota * de la matriz 9.2).
    """
    bitacora = (
        BitacoraAsistencia.objects.select_for_update()
        .filter(pk=id_bitacora, practica__estudiante=estudiante).first()
    )
    if bitacora is None:
        raise ValidationError('La bitácora no existe o no le pertenece.')
    if bitacora.estado_validacion != BitacoraAsistencia.OBSERVADO:
        raise ValidationError('Solo se pueden corregir bitácoras observadas por el supervisor.')
    if not bitacora.practica.permite_bitacoras:
        raise ValidationError('La práctica ya no permite modificar bitácoras.')
    validar_datos_bitacora(bitacora.practica, bitacora.fecha, datos.get('hora_entrada'), datos.get('hora_salida'),
                           datos['horas_registradas'])
    bitacora.hora_entrada = datos.get('hora_entrada')
    bitacora.hora_salida = datos.get('hora_salida')
    bitacora.horas_registradas = datos['horas_registradas']
    bitacora.actividades_detalle = datos['actividades_detalle']
    bitacora.estado_validacion = BitacoraAsistencia.PENDIENTE
    bitacora.fecha_validacion = None
    bitacora.save()
    actor = actor_usuario(estudiante, request)
    registrar_evento(
        'BITACORA_CORREGIDA', actor=actor, bitacora=bitacora,
        detalle={'estado_anterior': BitacoraAsistencia.OBSERVADO, 'estado_nuevo': BitacoraAsistencia.PENDIENTE,
                 'horas_registradas': float(bitacora.horas_registradas)},
    )
    _emitir_enlace(bitacora, actor, request)
    return bitacora


def registrar_token_rechazado(error, request, id_bitacora=None, id_practica=None):
    """Deja constancia del intento y, si el token existía, avisa a Secretaría (flujo 2 del informe)."""
    token = error.token
    registrar_evento(
        'TOKEN_RECHAZADO',
        actor={'tipo': 'SupervisorEmpresarial' if token else 'Desconocido',
               'id_supervisor_empresarial': token.supervisor_empresarial_id if token else None,
               'ip_origen': actor_usuario(None, request)['ip_origen']},
        practica=token.practica if token else None,
        detalle={'motivo': error.motivo, 'id_bitacora_solicitada': id_bitacora,
                 'id_practica_solicitada': id_practica},
        resultado='DENEGADO', mecanismo='TOKEN_TEMPORAL',
    )
    if token is not None and error.motivo in ('expirado', 'usado', 'revocado'):
        token_service.notificar_secretaria_token_rechazado(token)


@transaction.atomic
def resolver_validacion_externa(token_plano, id_bitacora, decision, observacion, request=None):
    """CP-05, CP-06, CP-07 y CP-12: el supervisor aprueba u observa la bitácora con su token."""
    token = token_service.validar_token(
        token_plano, TokenAcceso.TIPO_VALIDACION_BITACORA, id_bitacora=id_bitacora, bloquear=True
    )
    bitacora = BitacoraAsistencia.objects.select_for_update().get(pk=token.bitacora_id)
    if bitacora.estado_validacion != BitacoraAsistencia.PENDIENTE:
        raise ValidationError('Esta bitácora ya fue revisada.')
    observacion = (observacion or '').strip()
    if decision not in ('aprobar', 'rechazar'):
        raise ValidationError('Seleccione "Aprobar" o "Rechazar".')
    if decision == 'rechazar' and not observacion:
        # RN04: el rechazo exige una observación; el token NO se consume y la bitácora sigue pendiente
        raise ValidationError({'observacion': 'Debe ingresar el motivo de la observación para rechazar la bitácora.'})

    expediente = ExpedientePractica.objects.select_for_update().get(pk=bitacora.practica_id)
    estado_anterior = bitacora.estado_validacion
    bitacora.fecha_validacion = timezone.now()
    bitacora.observacion_supervisor = observacion or None
    if decision == 'aprobar':
        bitacora.estado_validacion = BitacoraAsistencia.APROBADO
        # RN02: recién ahora las horas se suman al total aprobado del expediente
        ExpedientePractica.objects.filter(pk=expediente.pk).update(
            horas_acumuladas_aprobadas=F('horas_acumuladas_aprobadas') + bitacora.horas_registradas
        )
        expediente.refresh_from_db()
    else:
        bitacora.estado_validacion = BitacoraAsistencia.OBSERVADO
    bitacora.save(update_fields=['estado_validacion', 'observacion_supervisor', 'fecha_validacion'])
    token_service.marcar_usado(token)  # el enlace queda inválido de inmediato (RF06)

    registrar_evento(
        'VALIDACION_BITACORA_EXTERNA',
        actor=actor_supervisor(token.supervisor_empresarial, request),
        bitacora=bitacora,
        detalle={'estado_anterior': estado_anterior, 'estado_nuevo': bitacora.estado_validacion,
                 'horas_registradas': float(bitacora.horas_registradas),
                 'horas_acumuladas_aprobadas': float(expediente.horas_acumuladas_aprobadas)},
        mecanismo='TOKEN_TEMPORAL',
    )

    if decision == 'aprobar':
        from apps.evaluaciones.services import pasar_a_cierre_si_corresponde
        pasar_a_cierre_si_corresponde(expediente, request)
    return bitacora


@transaction.atomic
def reenviar_enlace_bitacora(secretaria, expediente, id_bitacora, request=None):
    bitacora = BitacoraAsistencia.objects.select_related('practica__supervisor_empresarial').filter(
        pk=id_bitacora, practica=expediente
    ).first()
    if bitacora is None or bitacora.estado_validacion != BitacoraAsistencia.PENDIENTE:
        raise ValidationError('Solo se puede reenviar el enlace de una bitácora pendiente.')
    return _emitir_enlace(bitacora, actor_usuario(secretaria, request), request)
