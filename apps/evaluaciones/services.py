"""Evaluaciones y CierreValidationService (RF07, RF08, RF11, RN07)."""
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.alertas_dashboard.services import actor_supervisor, actor_usuario, registrar_evento
from apps.bitacoras.models import BitacoraAsistencia
from apps.practicas.models import ExpedientePractica
from apps.usuarios_rbac import services as token_service
from apps.usuarios_rbac.models import TokenAcceso

from .models import EvaluacionDesempeno

ESTADOS_EVALUABLES = (ExpedientePractica.EN_CURSO, ExpedientePractica.EN_CIERRE)


def requisitos_pendientes_cierre(expediente):
    """Filtro previo de la visación (RN07): devuelve la lista de requisitos que faltan."""
    pendientes = []
    if not expediente.horas_completas:
        pendientes.append(
            f'Horas aprobadas incompletas: {expediente.horas_acumuladas_aprobadas} de '
            f'{expediente.horas_totales_requeridas} (se exige el 100%).'
        )
    sin_validar = expediente.bitacoras.filter(
        estado_validacion__in=[BitacoraAsistencia.PENDIENTE, BitacoraAsistencia.OBSERVADO]
    ).count()
    if sin_validar:
        pendientes.append(f'Hay {sin_validar} bitácora(s) pendiente(s) de validación o con observaciones.')
    completadas = set(
        EvaluacionDesempeno.objects.filter(practica=expediente, estado_evaluacion=EvaluacionDesempeno.COMPLETADA)
        .values_list('tipo_evaluacion', flat=True)
    )
    if EvaluacionDesempeno.LABORAL not in completadas:
        pendientes.append('Falta la evaluación laboral del Supervisor Empresarial.')
    if EvaluacionDesempeno.ACADEMICA not in completadas:
        pendientes.append('Falta la evaluación académica del Docente Supervisor.')
    return pendientes


def _emitir_enlace_evaluacion(expediente, actor):
    registro, token_plano = token_service.generar_token(
        expediente, expediente.supervisor_empresarial, TokenAcceso.TIPO_EVALUACION_LABORAL
    )
    registrar_evento(
        'TOKEN_GENERADO', actor=actor, practica=expediente,
        detalle={'id_token': registro.id_token, 'tipo': registro.tipo,
                 'fecha_expiracion': registro.fecha_expiracion.isoformat()},
    )
    transaction.on_commit(lambda: token_service.enviar_enlace_evaluacion(expediente, token_plano))
    return registro


def pasar_a_cierre_si_corresponde(expediente, request=None):
    """Al completar el 100% de horas aprobadas, el expediente pasa a "En cierre"
    y se envía al Supervisor Empresarial el enlace para la evaluación laboral (HU07)."""
    if expediente.estado_practica != ExpedientePractica.EN_CURSO or not expediente.horas_completas:
        return False
    expediente.estado_practica = ExpedientePractica.EN_CIERRE
    expediente.save(update_fields=['estado_practica'])
    actor = {'tipo': 'Sistema'}
    registrar_evento(
        'CAMBIO_ESTADO_PRACTICA', actor=actor, practica=expediente,
        detalle={'estado_anterior': ExpedientePractica.EN_CURSO, 'estado_nuevo': ExpedientePractica.EN_CIERRE,
                 'motivo': '100% de horas aprobadas'},
    )
    ya_evaluada = EvaluacionDesempeno.objects.filter(
        practica=expediente, tipo_evaluacion=EvaluacionDesempeno.LABORAL,
        estado_evaluacion=EvaluacionDesempeno.COMPLETADA,
    ).exists()
    if not ya_evaluada:
        _emitir_enlace_evaluacion(expediente, actor)
    return True


@transaction.atomic
def reenviar_enlace_evaluacion(secretaria, expediente, request=None):
    expediente = ExpedientePractica.objects.select_for_update().get(pk=expediente.pk)
    if expediente.estado_practica != ExpedientePractica.EN_CIERRE:
        raise ValidationError('El enlace de evaluación laboral se envía cuando la práctica está "En cierre".')
    if EvaluacionDesempeno.objects.filter(practica=expediente, tipo_evaluacion=EvaluacionDesempeno.LABORAL,
                                          estado_evaluacion=EvaluacionDesempeno.COMPLETADA).exists():
        raise ValidationError('La evaluación laboral ya fue registrada.')
    return _emitir_enlace_evaluacion(expediente, actor_usuario(secretaria, request))


def _validar_calificacion(calificacion):
    if calificacion is None:
        raise ValidationError({'calificacion': 'Ingrese la calificación.'})


@transaction.atomic
def registrar_evaluacion_academica(docente, id_practica, calificacion, observaciones, request=None):
    """RF07 / HU08: el Docente Supervisor registra o actualiza la evaluación académica."""
    expediente = ExpedientePractica.objects.select_for_update().filter(pk=id_practica, docente=docente).first()
    if expediente is None:
        raise ValidationError('El expediente no existe o no está asignado a usted.')
    if expediente.estado_practica not in ESTADOS_EVALUABLES:
        raise ValidationError('La evaluación académica se registra con la práctica "En curso" o "En cierre".')
    _validar_calificacion(calificacion)
    evaluacion, creada = EvaluacionDesempeno.objects.update_or_create(
        practica=expediente, tipo_evaluacion=EvaluacionDesempeno.ACADEMICA,
        defaults={
            'evaluador_usuario': docente,
            'evaluador_empresarial': None,
            'calificacion': calificacion,
            'observaciones': (observaciones or '').strip() or None,
            'estado_evaluacion': EvaluacionDesempeno.COMPLETADA,
            'fecha_evaluacion': timezone.now(),
        },
    )
    registrar_evento(
        'EVALUACION_REGISTRADA', actor=actor_usuario(docente, request), practica=expediente,
        detalle={'tipo_evaluacion': EvaluacionDesempeno.ACADEMICA, 'operacion': 'creacion' if creada else 'modificacion',
                 'calificacion': float(calificacion), 'estado_nuevo': EvaluacionDesempeno.COMPLETADA},
    )
    return evaluacion


@transaction.atomic
def registrar_evaluacion_laboral(token_plano, id_practica, calificacion, observaciones, request=None):
    """RF08 / HU07: el Supervisor Empresarial registra la evaluación laboral con su token."""
    token = token_service.validar_token(
        token_plano, TokenAcceso.TIPO_EVALUACION_LABORAL, id_practica=id_practica, bloquear=True
    )
    expediente = ExpedientePractica.objects.select_for_update().get(pk=token.practica_id)
    if expediente.estado_practica not in ESTADOS_EVALUABLES:
        raise ValidationError('La práctica no se encuentra en etapa de evaluación.')
    if expediente.supervisor_empresarial_id != token.supervisor_empresarial_id:
        raise ValidationError('El enlace no corresponde al supervisor asignado a esta práctica.')
    _validar_calificacion(calificacion)
    evaluacion, creada = EvaluacionDesempeno.objects.update_or_create(
        practica=expediente, tipo_evaluacion=EvaluacionDesempeno.LABORAL,
        defaults={
            'evaluador_usuario': None,
            'evaluador_empresarial': token.supervisor_empresarial,
            'calificacion': calificacion,
            'observaciones': (observaciones or '').strip() or None,
            'estado_evaluacion': EvaluacionDesempeno.COMPLETADA,
            'fecha_evaluacion': timezone.now(),
        },
    )
    token_service.marcar_usado(token)
    registrar_evento(
        'EVALUACION_REGISTRADA', actor=actor_supervisor(token.supervisor_empresarial, request), practica=expediente,
        detalle={'tipo_evaluacion': EvaluacionDesempeno.LABORAL, 'operacion': 'creacion' if creada else 'modificacion',
                 'calificacion': float(calificacion), 'estado_nuevo': EvaluacionDesempeno.COMPLETADA},
        mecanismo='TOKEN_TEMPORAL',
    )
    return evaluacion


@transaction.atomic
def visar_cierre(jefe, id_practica, aprobar, observacion, request=None):
    """RF11 / HU10 / CP-10: visación final del Jefe de Carrera.

    - Aprobar: solo si no hay requisitos pendientes (RN07).
    - Rechazar (Reprobada): exige observación.
    """
    expediente = ExpedientePractica.objects.select_for_update().get(pk=id_practica)
    if expediente.estado_practica not in ESTADOS_EVALUABLES:
        raise ValidationError('Solo se pueden visar prácticas "En curso" o "En cierre".')
    observacion = (observacion or '').strip()
    pendientes = requisitos_pendientes_cierre(expediente)
    if pendientes or expediente.estado_practica != ExpedientePractica.EN_CIERRE:
        registrar_evento(
            'VISACION_BLOQUEADA', actor=actor_usuario(jefe, request), practica=expediente,
            detalle={'requisitos_pendientes': pendientes, 'decision_intentada': 'aprobar' if aprobar else 'rechazar'},
            resultado='BLOQUEADO',
        )
        raise ValidationError(['No se puede realizar la visación: existen requisitos pendientes.'] + pendientes)
    if not aprobar and not observacion:
        raise ValidationError('Debe indicar el motivo para rechazar el cierre de la práctica.')

    estado_anterior = expediente.estado_practica
    expediente.estado_practica = ExpedientePractica.APROBADA if aprobar else ExpedientePractica.REPROBADA
    expediente.observacion = observacion or None
    expediente.save(update_fields=['estado_practica', 'observacion'])
    registrar_evento(
        'VISACION_FINAL', actor=actor_usuario(jefe, request), practica=expediente,
        detalle={'estado_anterior': estado_anterior, 'estado_nuevo': expediente.estado_practica,
                 'observacion': observacion or None},
    )
    return expediente
