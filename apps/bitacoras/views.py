from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from apps.practicas.models import ExpedientePractica
from apps.usuarios_rbac.decorators import rol_requerido
from apps.usuarios_rbac.models import Rol, TokenAcceso
from apps.usuarios_rbac.services import TokenInvalido, validar_token

from . import services
from .forms import BitacoraForm, ValidacionExternaForm
from .models import BitacoraAsistencia

MENSAJE_ENLACE_INVALIDO = 'El enlace de validación ha expirado o ya fue utilizado. Se ha notificado a Secretaría.'
MENSAJE_NO_AUTORIZADO = 'Acceso no autorizado: el enlace no corresponde a este recurso.'


def _aplicar_errores(formulario, error):
    if hasattr(error, 'error_dict'):
        for campo, lista in error.message_dict.items():
            formulario.add_error(campo if campo in formulario.fields else None, lista)
    else:
        formulario.add_error(None, error.messages)


@rol_requerido(Rol.ESTUDIANTE)
def mis_bitacoras(request):
    """Historial de bitácoras del estudiante con su estado de validación."""
    expediente = (
        ExpedientePractica.objects.filter(estudiante=request.user).select_related('convenio__empresa').first()
    )
    bitacoras = BitacoraAsistencia.objects.filter(practica__estudiante=request.user).select_related('practica')
    return render(request, 'bitacoras/mis_bitacoras.html', {'bitacoras': bitacoras, 'expediente': expediente})


@rol_requerido(Rol.ESTUDIANTE)
@require_http_methods(['GET', 'POST'])
def nueva_bitacora(request):
    """Registro de bitácora con autoguardado local cada 30 segundos (RNF03, CP-04)."""
    expediente = ExpedientePractica.objects.filter(
        estudiante=request.user, estado_practica__in=[ExpedientePractica.VALIDADA, ExpedientePractica.EN_CURSO]
    ).first()
    formulario = BitacoraForm(request.POST or None)
    if request.method == 'POST' and expediente is not None and formulario.is_valid():
        try:
            services.registrar_bitacora(request.user, formulario.cleaned_data, request)
        except ValidationError as error:
            _aplicar_errores(formulario, error)
        else:
            messages.success(request, 'Bitácora enviada a validación. Quedó en estado "Pendiente"; las horas se '
                                      'sumarán cuando el Supervisor Empresarial la apruebe.')
            # ?registrada=1 le indica al navegador que puede borrar el borrador local
            return redirect(reverse('bitacoras:mis_bitacoras') + '?registrada=1')
    if request.method == 'POST':
        messages.error(request, 'La bitácora no fue guardada. Revise los campos marcados en rojo.')
    return render(request, 'bitacoras/bitacora_form.html', {
        'formulario': formulario, 'expediente': expediente, 'titulo': 'Registrar bitácora',
        'clave_borrador': f'sgp_borrador_bitacora_{expediente.id_practica}' if expediente else '',
    }, status=400 if request.method == 'POST' else 200)


@rol_requerido(Rol.ESTUDIANTE)
@require_http_methods(['GET', 'POST'])
def corregir_bitacora(request, id_bitacora):
    bitacora = get_object_or_404(BitacoraAsistencia, pk=id_bitacora, practica__estudiante=request.user)
    if bitacora.estado_validacion != BitacoraAsistencia.OBSERVADO:
        messages.error(request, 'Solo se pueden corregir bitácoras observadas por el supervisor.')
        return redirect('bitacoras:mis_bitacoras')
    inicial = {
        'fecha': bitacora.fecha, 'hora_entrada': bitacora.hora_entrada, 'hora_salida': bitacora.hora_salida,
        'horas_registradas': bitacora.horas_registradas, 'actividades_detalle': bitacora.actividades_detalle,
    }
    formulario = BitacoraForm(request.POST or None, initial=inicial, fecha_bloqueada=True)
    if request.method == 'POST' and formulario.is_valid():
        try:
            services.corregir_bitacora(request.user, id_bitacora, formulario.cleaned_data, request)
        except ValidationError as error:
            _aplicar_errores(formulario, error)
        else:
            messages.success(request, 'Bitácora corregida y enviada nuevamente a validación.')
            return redirect('bitacoras:mis_bitacoras')
    return render(request, 'bitacoras/bitacora_form.html', {
        'formulario': formulario, 'expediente': bitacora.practica, 'bitacora': bitacora,
        'titulo': 'Corregir bitácora observada', 'clave_borrador': '',
    }, status=400 if request.method == 'POST' else 200)


@require_http_methods(['GET', 'POST'])
def validar_bitacora_externa(request, id_bitacora, token):
    """UI-04: acceso del Supervisor Empresarial sin credenciales institucionales."""
    try:
        registro = validar_token(token, TokenAcceso.TIPO_VALIDACION_BITACORA, id_bitacora=id_bitacora)
    except TokenInvalido as error:
        services.registrar_token_rechazado(error, request, id_bitacora=id_bitacora)
        no_autorizado = error.motivo in ('recurso_no_autorizado', 'tipo_incorrecto', 'inexistente')
        return render(request, 'externo/resultado.html', {
            'titulo': 'Enlace no válido',
            'mensaje': MENSAJE_NO_AUTORIZADO if error.motivo == 'recurso_no_autorizado' else MENSAJE_ENLACE_INVALIDO,
            'error': True,
        }, status=403 if no_autorizado else 410)

    bitacora = registro.bitacora
    formulario = ValidacionExternaForm(request.POST or None)
    if request.method == 'POST' and formulario.is_valid():
        try:
            services.resolver_validacion_externa(
                token, id_bitacora, formulario.cleaned_data['decision'], formulario.cleaned_data['observacion'], request
            )
        except TokenInvalido as error:
            services.registrar_token_rechazado(error, request, id_bitacora=id_bitacora)
            return render(request, 'externo/resultado.html', {
                'titulo': 'Enlace no válido', 'mensaje': MENSAJE_ENLACE_INVALIDO, 'error': True}, status=410)
        except ValidationError as error:
            _aplicar_errores(formulario, error)
        else:
            aprobada = formulario.cleaned_data['decision'] == 'aprobar'
            return render(request, 'externo/resultado.html', {
                'titulo': 'Validación registrada',
                'mensaje': 'La bitácora fue aprobada. Gracias por su validación.' if aprobada else
                           'La bitácora fue observada y el estudiante recibirá su comentario.',
                'error': False,
            })
    return render(request, 'externo/validar_bitacora.html', {
        'bitacora': bitacora, 'practica': bitacora.practica, 'formulario': formulario,
    }, status=400 if request.method == 'POST' else 200)
