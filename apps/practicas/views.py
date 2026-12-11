from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.alertas_dashboard.services import actor_usuario, eventos_por_practica, registrar_evento
from apps.bitacoras.models import BitacoraAsistencia
from apps.bitacoras.services import reenviar_enlace_bitacora
from apps.evaluaciones.models import EvaluacionDesempeno
from apps.evaluaciones.services import reenviar_enlace_evaluacion, requisitos_pendientes_cierre
from apps.usuarios_rbac.decorators import rol_requerido
from apps.usuarios_rbac.models import Rol

from . import services
from .forms import ObservacionForm, SolicitudForm, ValidarSolicitudForm
from .models import Documento, ExpedientePractica


@rol_requerido(Rol.ESTUDIANTE)
def panel_estudiante(request):
    """UI-03: estado del expediente, avance de horas y últimas bitácoras."""
    expediente = services.practica_activa(request.user)
    historial = ExpedientePractica.objects.filter(estudiante=request.user).select_related('convenio__empresa')
    ultimas = []
    resumen = {}
    if expediente is not None:
        bitacoras = BitacoraAsistencia.objects.filter(practica=expediente)
        ultimas = bitacoras.order_by('-fecha')[:5]
        resumen = {
            'total': bitacoras.count(),
            'pendientes': bitacoras.filter(estado_validacion=BitacoraAsistencia.PENDIENTE).count(),
            'observadas': bitacoras.filter(estado_validacion=BitacoraAsistencia.OBSERVADO).count(),
        }
    return render(request, 'practicas/panel_estudiante.html', {
        'expediente': expediente, 'ultimas': ultimas, 'resumen': resumen, 'historial': historial,
    })


@rol_requerido(Rol.ESTUDIANTE)
def nueva_solicitud(request):
    """UI-02 / RF01: formulario de solicitud de práctica."""
    activa = services.practica_activa(request.user)
    formulario = SolicitudForm(request.POST or None, request.FILES or None)
    if request.method == 'POST':
        if activa is not None:
            messages.error(request, 'Ya tiene una práctica activa. No puede registrar otra solicitud.')
        elif formulario.is_valid():
            datos = formulario.cleaned_data
            try:
                expediente = services.crear_solicitud(
                    request.user, datos['convenio'], datos['horas_totales_requeridas'],
                    datos['fecha_inicio'], datos['fecha_termino'], datos['carta_aceptacion'], request,
                )
            except ValidationError as error:
                # RN01 u otra regla de negocio: se informa y no se crea el expediente (CP-02)
                formulario.add_error('convenio', error.messages[0])
                messages.error(request, error.messages[0])
            else:
                messages.success(request, f'Solicitud enviada. Su expediente N° {expediente.id_practica} quedó '
                                          'en estado "Solicitada" y será revisado por Secretaría.')
                return redirect('practicas:panel_estudiante')
        else:
            messages.error(request, 'La solicitud no fue enviada. Revise los campos marcados en rojo.')
    return render(request, 'practicas/solicitud_form.html', {
        'formulario': formulario, 'activa': activa, 'usuario': request.user,
    }, status=400 if request.method == 'POST' else 200)


@rol_requerido(Rol.SECRETARIA, Rol.DOCENTE, Rol.JEFE_CARRERA)
def solicitudes(request):
    """Listado de solicitudes y expedientes (cada rol ve solo lo que le corresponde)."""
    estado = request.GET.get('estado', '')
    lista = services.expedientes_visibles(request.user)
    if estado in dict(ExpedientePractica.ESTADOS):
        lista = lista.filter(estado_practica=estado)
    return render(request, 'practicas/solicitudes.html', {
        'expedientes': lista, 'estados': ExpedientePractica.ESTADOS, 'estado_actual': estado,
    })


def _expediente_autorizado(request, id_practica):
    expediente = get_object_or_404(
        ExpedientePractica.objects.select_related('estudiante', 'convenio__empresa', 'docente', 'supervisor_empresarial'),
        pk=id_practica,
    )
    if not services.puede_ver_expediente(request.user, expediente):
        registrar_evento(
            'ACCESO_DENEGADO', actor=actor_usuario(request.user, request), practica=expediente,
            detalle={'ruta': request.path, 'motivo': 'expediente_no_asignado'}, resultado='DENEGADO',
        )
        raise PermissionDenied
    return expediente


@rol_requerido(Rol.ESTUDIANTE, Rol.SECRETARIA, Rol.DOCENTE, Rol.JEFE_CARRERA)
def expediente_detalle(request, id_practica):
    expediente = _expediente_autorizado(request, id_practica)
    usuario = request.user
    contexto = {
        'expediente': expediente,
        'documentos': expediente.documentos.all(),
        'bitacoras': expediente.bitacoras.order_by('-fecha'),
        'evaluaciones': EvaluacionDesempeno.objects.filter(practica=expediente),
        'pendientes_cierre': requisitos_pendientes_cierre(expediente),
    }
    if usuario.es_secretaria and expediente.estado_practica == ExpedientePractica.SOLICITADA:
        contexto['form_validar'] = ValidarSolicitudForm(expediente=expediente)
        contexto['form_rechazar'] = ObservacionForm()
    if usuario.es_jefe_carrera and expediente.estado_practica in (ExpedientePractica.EN_CURSO, ExpedientePractica.EN_CIERRE):
        contexto['form_visacion'] = ObservacionForm()
    if usuario.es_secretaria or usuario.es_jefe_carrera:
        contexto['auditoria'], contexto['auditoria_disponible'] = eventos_por_practica(expediente.id_practica)
    return render(request, 'practicas/expediente_detalle.html', contexto)


@require_POST
@rol_requerido(Rol.SECRETARIA)
def validar(request, id_practica):
    expediente = get_object_or_404(ExpedientePractica.objects.select_related('convenio'), pk=id_practica)
    formulario = ValidarSolicitudForm(request.POST, expediente=expediente)
    if not formulario.is_valid():
        messages.error(request, 'Seleccione un Docente Supervisor y un Supervisor Empresarial válidos.')
        return redirect('practicas:expediente', id_practica=id_practica)
    try:
        services.validar_solicitud(request.user, id_practica, formulario.cleaned_data['docente'],
                                   formulario.cleaned_data['supervisor'], request)
    except ValidationError as error:
        messages.error(request, error.messages[0])
    else:
        messages.success(request, 'Solicitud validada. Se asignaron los tutores y se descontó un cupo del convenio.')
    return redirect('practicas:expediente', id_practica=id_practica)


@require_POST
@rol_requerido(Rol.SECRETARIA)
def rechazar(request, id_practica):
    get_object_or_404(ExpedientePractica, pk=id_practica)
    try:
        services.rechazar_solicitud(request.user, id_practica, request.POST.get('observacion'), request)
    except ValidationError as error:
        messages.error(request, error.messages[0])
    else:
        messages.success(request, 'La solicitud fue rechazada y el motivo quedó registrado.')
    return redirect('practicas:expediente', id_practica=id_practica)


@require_POST
@rol_requerido(Rol.SECRETARIA)
def reenviar_enlace(request, id_practica):
    """Riesgo R-05: reenvío del enlace al Supervisor Empresarial (revoca el anterior)."""
    expediente = get_object_or_404(ExpedientePractica, pk=id_practica)
    try:
        if request.POST.get('tipo') == 'evaluacion':
            reenviar_enlace_evaluacion(request.user, expediente, request)
        else:
            id_bitacora = int(request.POST.get('id_bitacora', '0'))
            reenviar_enlace_bitacora(request.user, expediente, id_bitacora, request)
    except (ValidationError, ValueError) as error:
        mensaje = error.messages[0] if isinstance(error, ValidationError) else 'Solicitud no válida.'
        messages.error(request, mensaje)
    else:
        messages.success(request, 'Se generó un nuevo enlace y se envió al Supervisor Empresarial.')
    return redirect('practicas:expediente', id_practica=id_practica)


@rol_requerido(Rol.ESTUDIANTE, Rol.SECRETARIA, Rol.DOCENTE, Rol.JEFE_CARRERA)
def descargar_documento(request, id_documento):
    """Los documentos no son públicos: se entregan solo a quien puede ver el expediente."""
    documento = get_object_or_404(Documento.objects.select_related('practica'), pk=id_documento)
    _expediente_autorizado(request, documento.practica_id)
    try:
        archivo = documento.ruta_archivo.open('rb')
    except FileNotFoundError:
        raise Http404('Archivo no encontrado.')
    return FileResponse(archivo, as_attachment=True, filename=documento.nombre_archivo)
