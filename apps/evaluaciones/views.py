from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from apps.bitacoras.models import BitacoraAsistencia
from apps.bitacoras.services import registrar_token_rechazado
from apps.bitacoras.views import MENSAJE_ENLACE_INVALIDO, MENSAJE_NO_AUTORIZADO, _aplicar_errores
from apps.practicas.models import ExpedientePractica
from apps.usuarios_rbac.decorators import rol_requerido
from apps.usuarios_rbac.models import Rol, TokenAcceso
from apps.usuarios_rbac.services import TokenInvalido, validar_token

from . import services
from .forms import EvaluacionForm
from .models import EvaluacionDesempeno


@rol_requerido(Rol.DOCENTE)
def panel_docente(request):
    """UI-05: estudiantes asignados, avance y pendientes."""
    expedientes = (
        ExpedientePractica.objects.filter(docente=request.user)
        .select_related('estudiante', 'convenio__empresa')
        .annotate(
            # distinct=True evita conteos inflados al unir dos tablas en la misma consulta
            bitacoras_pendientes=Count('bitacoras', distinct=True,
                                       filter=Q(bitacoras__estado_validacion=BitacoraAsistencia.PENDIENTE)),
            academica_completa=Count('evaluaciones', distinct=True, filter=Q(
                evaluaciones__tipo_evaluacion=EvaluacionDesempeno.ACADEMICA,
                evaluaciones__estado_evaluacion=EvaluacionDesempeno.COMPLETADA)),
        )
    )
    activos = [e for e in expedientes if e.estado_practica in services.ESTADOS_EVALUABLES]
    return render(request, 'evaluaciones/panel_docente.html', {
        'expedientes': expedientes,
        'total_asignados': len(expedientes),
        'total_bitacoras_pendientes': sum(e.bitacoras_pendientes for e in expedientes),
        'total_evaluaciones_pendientes': sum(1 for e in activos if not e.academica_completa),
    })


@rol_requerido(Rol.DOCENTE)
@require_http_methods(['GET', 'POST'])
def evaluacion_academica(request, id_practica):
    """RF07: pauta académica y retroalimentación formativa del Docente Supervisor."""
    expediente = get_object_or_404(
        ExpedientePractica.objects.select_related('estudiante', 'convenio__empresa'), pk=id_practica,
        docente=request.user,
    )
    existente = EvaluacionDesempeno.objects.filter(
        practica=expediente, tipo_evaluacion=EvaluacionDesempeno.ACADEMICA
    ).first()
    inicial = {'calificacion': existente.calificacion, 'observaciones': existente.observaciones} if existente else None
    formulario = EvaluacionForm(request.POST or None, initial=inicial)
    if request.method == 'POST' and formulario.is_valid():
        try:
            services.registrar_evaluacion_academica(
                request.user, id_practica, formulario.cleaned_data['calificacion'],
                formulario.cleaned_data['observaciones'], request,
            )
        except ValidationError as error:
            _aplicar_errores(formulario, error)
        else:
            messages.success(request, 'Evaluación académica guardada (estado "Completada").')
            return redirect('practicas:expediente', id_practica=id_practica)
    return render(request, 'evaluaciones/evaluacion_form.html', {
        'formulario': formulario, 'expediente': expediente, 'titulo': 'Evaluación académica',
    }, status=400 if request.method == 'POST' else 200)


@require_http_methods(['GET', 'POST'])
def evaluacion_laboral_externa(request, id_practica, token):
    """RF08: pauta laboral del Supervisor Empresarial mediante enlace de un solo uso."""
    try:
        registro = validar_token(token, TokenAcceso.TIPO_EVALUACION_LABORAL, id_practica=id_practica)
    except TokenInvalido as error:
        registrar_token_rechazado(error, request, id_practica=id_practica)
        no_autorizado = error.motivo in ('recurso_no_autorizado', 'tipo_incorrecto', 'inexistente')
        return render(request, 'externo/resultado.html', {
            'titulo': 'Enlace no válido',
            'mensaje': MENSAJE_NO_AUTORIZADO if error.motivo == 'recurso_no_autorizado' else MENSAJE_ENLACE_INVALIDO,
            'error': True,
        }, status=403 if no_autorizado else 410)

    formulario = EvaluacionForm(request.POST or None)
    if request.method == 'POST' and formulario.is_valid():
        try:
            services.registrar_evaluacion_laboral(
                token, id_practica, formulario.cleaned_data['calificacion'],
                formulario.cleaned_data['observaciones'], request,
            )
        except TokenInvalido as error:
            registrar_token_rechazado(error, request, id_practica=id_practica)
            return render(request, 'externo/resultado.html', {
                'titulo': 'Enlace no válido', 'mensaje': MENSAJE_ENLACE_INVALIDO, 'error': True}, status=410)
        except ValidationError as error:
            _aplicar_errores(formulario, error)
        else:
            return render(request, 'externo/resultado.html', {
                'titulo': 'Evaluación registrada',
                'mensaje': 'La evaluación de desempeño laboral fue registrada. Gracias.',
                'error': False,
            })
    return render(request, 'externo/evaluacion_laboral.html', {
        'practica': registro.practica, 'formulario': formulario,
    }, status=400 if request.method == 'POST' else 200)


@rol_requerido(Rol.JEFE_CARRERA)
def visacion(request):
    """UI-06: expedientes en curso o en cierre con el estado de sus requisitos."""
    expedientes = ExpedientePractica.objects.filter(
        estado_practica__in=services.ESTADOS_EVALUABLES
    ).select_related('estudiante', 'convenio__empresa')
    filas = [(e, services.requisitos_pendientes_cierre(e)) for e in expedientes]
    return render(request, 'evaluaciones/visacion.html', {'filas': filas})


@require_POST
@rol_requerido(Rol.JEFE_CARRERA)
def visar(request, id_practica):
    get_object_or_404(ExpedientePractica, pk=id_practica)
    aprobar = request.POST.get('decision') == 'aprobar'
    try:
        services.visar_cierre(request.user, id_practica, aprobar, request.POST.get('observacion'), request)
    except ValidationError as error:
        for mensaje in error.messages:
            messages.error(request, mensaje)
    else:
        messages.success(request, 'Visación registrada: práctica ' + ('aprobada.' if aprobar else 'reprobada.'))
    return redirect('practicas:expediente', id_practica=id_practica)
