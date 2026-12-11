from datetime import datetime, time

from django.shortcuts import render
from django.utils import timezone

from apps.usuarios_rbac.decorators import rol_requerido
from apps.usuarios_rbac.models import Rol

from .services import eventos_recientes

EVENTOS = [
    'LOGIN_EXITOSO', 'LOGIN_FALLIDO', 'LOGOUT', 'ACCESO_DENEGADO',
    'SOLICITUD_CREADA', 'SOLICITUD_RECHAZADA_POR_REGLA', 'SOLICITUD_VALIDADA', 'SOLICITUD_RECHAZADA',
    'BITACORA_REGISTRADA', 'BITACORA_CORREGIDA', 'TOKEN_GENERADO', 'TOKEN_RECHAZADO',
    'VALIDACION_BITACORA_EXTERNA', 'EVALUACION_REGISTRADA', 'VISACION_FINAL', 'VISACION_BLOQUEADA',
    'EMPRESA_GUARDADA', 'CONVENIO_GUARDADO', 'SUPERVISOR_GUARDADO', 'TOKENS_EXPIRADOS_REVOCADOS',
]


def _fecha(valor, fin_del_dia=False):
    try:
        dia = datetime.strptime(valor, '%Y-%m-%d').date()
    except (TypeError, ValueError):
        return None
    return timezone.make_aware(datetime.combine(dia, time.max if fin_del_dia else time.min))


@rol_requerido(Rol.SECRETARIA, Rol.JEFE_CARRERA)
def auditoria(request):
    """Consulta de audit_logs por tipo de evento y rango de fechas."""
    evento = request.GET.get('evento') or None
    if evento not in EVENTOS:
        evento = None
    desde = _fecha(request.GET.get('desde'))
    hasta = _fecha(request.GET.get('hasta'), fin_del_dia=True)
    eventos, disponible = eventos_recientes(evento=evento, desde=desde, hasta=hasta)
    return render(request, 'alertas_dashboard/auditoria.html', {
        'eventos': eventos,
        'disponible': disponible,
        'tipos_evento': EVENTOS,
        'filtro': request.GET,
    })
