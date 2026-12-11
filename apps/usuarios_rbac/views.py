from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods, require_POST

from apps.alertas_dashboard.services import actor_usuario, ip_origen, registrar_evento

from .models import Rol

# Pantalla inicial de cada rol después de iniciar sesión
INICIO_POR_ROL = {
    Rol.ESTUDIANTE: 'practicas:panel_estudiante',
    Rol.SECRETARIA: 'practicas:solicitudes',
    Rol.DOCENTE: 'evaluaciones:panel_docente',
    Rol.JEFE_CARRERA: 'evaluaciones:visacion',
}


@require_http_methods(['GET', 'POST'])
def iniciar_sesion(request):
    """UI-01: inicio de sesión con correo y contraseña."""
    if request.user.is_authenticated:
        return redirect('usuarios_rbac:inicio')

    error = None
    correo = ''
    if request.method == 'POST':
        correo = request.POST.get('email', '').strip().lower()
        contrasena = request.POST.get('password', '')
        if not correo or not contrasena:
            error = 'Ingrese su correo electrónico y su contraseña.'
        else:
            usuario = authenticate(request, username=correo, password=contrasena)
            if usuario is None:
                # Mensaje genérico: no revela si el correo existe o si la cuenta está inactiva
                error = 'Correo o contraseña incorrectos.'
                registrar_evento(
                    'LOGIN_FALLIDO',
                    actor={'tipo': 'Anonimo', 'ip_origen': ip_origen(request)},
                    detalle={'correo_intentado': correo},
                    resultado='FALLIDO',
                )
            else:
                login(request, usuario)
                registrar_evento('LOGIN_EXITOSO', actor=actor_usuario(usuario, request))
                siguiente = request.POST.get('next') or request.GET.get('next')
                if siguiente and url_has_allowed_host_and_scheme(
                    siguiente, allowed_hosts={request.get_host()}, require_https=request.is_secure()
                ):
                    return redirect(siguiente)
                return redirect('usuarios_rbac:inicio')

    return render(request, 'usuarios_rbac/login.html', {
        'error': error,
        'correo': correo,
        'next': request.GET.get('next', ''),
    }, status=401 if error else 200)


@require_POST
def cerrar_sesion(request):
    if request.user.is_authenticated:
        registrar_evento('LOGOUT', actor=actor_usuario(request.user, request))
    logout(request)
    messages.info(request, 'Sesión cerrada correctamente.')
    return redirect('usuarios_rbac:login')


@login_required
def inicio(request):
    """Redirige a la pantalla principal según el rol del usuario."""
    destino = INICIO_POR_ROL.get(request.user.rol.nombre_rol)
    if destino is None:
        logout(request)
        return redirect('usuarios_rbac:login')
    return redirect(destino)
