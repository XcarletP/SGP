"""Control de acceso por rol (RBAC) validado en el backend, no solo ocultando botones."""
from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied

from apps.alertas_dashboard.services import actor_usuario, registrar_evento


def rol_requerido(*roles):
    """Permite la vista solo a usuarios autenticados con alguno de los roles indicados.

    Si el rol no corresponde responde HTTP 403 y deja el intento registrado en la auditoría.
    """

    def decorador(vista):
        @wraps(vista)
        def envoltura(request, *args, **kwargs):
            if not request.user.tiene_rol(*roles):
                registrar_evento(
                    'ACCESO_DENEGADO',
                    actor=actor_usuario(request.user, request),
                    detalle={'ruta': request.path, 'metodo': request.method, 'roles_permitidos': list(roles)},
                    resultado='DENEGADO',
                )
                raise PermissionDenied
            return vista(request, *args, **kwargs)

        return login_required(envoltura)

    return decorador
