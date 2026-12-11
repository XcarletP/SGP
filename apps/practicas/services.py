"""Reglas del expediente de práctica: solicitud (RF01), validación por Secretaría (RF04) y permisos por objeto."""
import os

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F

from apps.alertas_dashboard.services import actor_usuario, registrar_evento
from apps.convenios.models import Convenio
from apps.convenios.services import validar_convenio_habilitado
from apps.usuarios_rbac.models import Rol, Usuario

from .models import Documento, ExpedientePractica


def puede_ver_expediente(usuario, expediente):
    """Permiso por objeto: cada rol ve solo lo que le corresponde (matriz 9.2 del informe)."""
    if usuario.es_secretaria or usuario.es_jefe_carrera:
        return True
    if usuario.es_estudiante:
        return expediente.estudiante_id == usuario.id_usuario
    if usuario.es_docente:
        return expediente.docente_id == usuario.id_usuario
    return False


def expedientes_visibles(usuario):
    consulta = ExpedientePractica.objects.select_related(
        'estudiante', 'convenio__empresa', 'docente', 'supervisor_empresarial'
    )
    if usuario.es_secretaria or usuario.es_jefe_carrera:
        return consulta
    if usuario.es_docente:
        return consulta.filter(docente=usuario)
    if usuario.es_estudiante:
        return consulta.filter(estudiante=usuario)
    return consulta.none()


def practica_activa(estudiante):
    return (
        ExpedientePractica.objects.filter(estudiante=estudiante, estado_practica__in=ExpedientePractica.ESTADOS_ACTIVOS)
        .select_related('convenio__empresa', 'docente', 'supervisor_empresarial')
        .first()
    )


@transaction.atomic
def crear_solicitud(estudiante, convenio_id, horas_totales, fecha_inicio, fecha_termino, archivo, request=None):
    """Flujo 1 / CP-01 y CP-02: crea el expediente en estado "Solicitada" si se cumplen las reglas."""
    # Bloqueo de la fila del estudiante: evita dos solicitudes simultáneas del mismo alumno
    Usuario.objects.select_for_update().get(pk=estudiante.pk)
    if ExpedientePractica.objects.filter(
        estudiante=estudiante, estado_practica__in=ExpedientePractica.ESTADOS_ACTIVOS
    ).exists():
        raise ValidationError('Ya tiene una práctica activa. No puede registrar otra solicitud.', code='practica_activa')

    convenio = Convenio.objects.select_for_update().select_related('empresa').filter(pk=convenio_id).first()
    if convenio is None:
        raise ValidationError('Seleccione una empresa del catálogo de convenios.', code='convenio_inexistente')
    try:
        validar_convenio_habilitado(convenio)  # RN01
    except ValidationError as error:
        registrar_evento(
            'SOLICITUD_RECHAZADA_POR_REGLA',
            actor=actor_usuario(estudiante, request),
            detalle={'id_convenio': convenio.id_convenio, 'regla': 'RN01', 'motivo': error.messages[0]},
            resultado='BLOQUEADO',
        )
        raise

    expediente = ExpedientePractica.objects.create(
        estudiante=estudiante,
        convenio=convenio,
        estado_practica=ExpedientePractica.SOLICITADA,
        horas_totales_requeridas=horas_totales,
        fecha_inicio_practica=fecha_inicio,
        fecha_termino_practica=fecha_termino,
    )
    Documento.objects.create(
        practica=expediente,
        tipo_documento=Documento.TIPO_CARTA,
        nombre_archivo=os.path.basename(archivo.name)[:200],
        ruta_archivo=archivo,
    )
    registrar_evento(
        'SOLICITUD_CREADA',
        actor=actor_usuario(estudiante, request),
        practica=expediente,
        detalle={'estado_anterior': None, 'estado_nuevo': expediente.estado_practica,
                 'id_convenio': convenio.id_convenio, 'horas_totales_requeridas': horas_totales},
    )
    return expediente


@transaction.atomic
def validar_solicitud(secretaria, id_practica, docente, supervisor, request=None):
    """RF04 / HU03: Secretaría aprueba, asigna tutores y descuenta un cupo del convenio."""
    expediente = ExpedientePractica.objects.select_for_update().get(pk=id_practica)
    if expediente.estado_practica != ExpedientePractica.SOLICITADA:
        raise ValidationError('Solo se pueden validar solicitudes en estado "Solicitada".')
    # Bloqueo de la fila del convenio: dos funcionarios no pueden asignar el mismo último cupo
    convenio = Convenio.objects.select_for_update().get(pk=expediente.convenio_id)
    validar_convenio_habilitado(convenio)
    if not docente.tiene_rol(Rol.DOCENTE) or not docente.is_active:
        raise ValidationError('El docente seleccionado no es un Docente Supervisor activo.')
    if supervisor.empresa_id != convenio.empresa_id:
        raise ValidationError('El supervisor empresarial debe pertenecer a la empresa del convenio.')

    Convenio.objects.filter(pk=convenio.pk).update(cupos_disponibles=F('cupos_disponibles') - 1)
    expediente.docente = docente
    expediente.supervisor_empresarial = supervisor
    expediente.estado_practica = ExpedientePractica.VALIDADA
    expediente.save(update_fields=['docente', 'supervisor_empresarial', 'estado_practica'])
    expediente.documentos.filter(estado_revision=Documento.PENDIENTE).update(estado_revision=Documento.APROBADO)

    registrar_evento(
        'SOLICITUD_VALIDADA',
        actor=actor_usuario(secretaria, request),
        practica=expediente,
        detalle={'estado_anterior': ExpedientePractica.SOLICITADA, 'estado_nuevo': ExpedientePractica.VALIDADA,
                 'id_docente': docente.id_usuario,
                 'id_supervisor_empresarial': supervisor.id_supervisor_empresarial,
                 'cupos_restantes': convenio.cupos_disponibles - 1},
    )
    return expediente


@transaction.atomic
def rechazar_solicitud(secretaria, id_practica, observacion, request=None):
    """RF04: Secretaría rechaza la solicitud indicando el motivo (obligatorio)."""
    observacion = (observacion or '').strip()
    if not observacion:
        raise ValidationError('Debe indicar el motivo del rechazo.')
    expediente = ExpedientePractica.objects.select_for_update().get(pk=id_practica)
    if expediente.estado_practica != ExpedientePractica.SOLICITADA:
        raise ValidationError('Solo se pueden rechazar solicitudes en estado "Solicitada".')
    expediente.estado_practica = ExpedientePractica.RECHAZADA
    expediente.observacion = observacion
    expediente.save(update_fields=['estado_practica', 'observacion'])
    expediente.documentos.filter(estado_revision=Documento.PENDIENTE).update(
        estado_revision=Documento.OBSERVADO, observacion=observacion
    )
    registrar_evento(
        'SOLICITUD_RECHAZADA',
        actor=actor_usuario(secretaria, request),
        practica=expediente,
        detalle={'estado_anterior': ExpedientePractica.SOLICITADA, 'estado_nuevo': ExpedientePractica.RECHAZADA,
                 'observacion': observacion},
    )
    return expediente
