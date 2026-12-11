from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

from . import views

app_name = 'usuarios_rbac'

urlpatterns = [
    path('', views.inicio, name='inicio'),
    path('login/', views.iniciar_sesion, name='login'),
    path('logout/', views.cerrar_sesion, name='logout'),
    # Recuperación de contraseña (UI-01). El correo se escribe en los logs del servidor.
    path('recuperar/', auth_views.PasswordResetView.as_view(
        template_name='usuarios_rbac/recuperar_form.html',
        email_template_name='usuarios_rbac/recuperar_correo.txt',
        subject_template_name='usuarios_rbac/recuperar_asunto.txt',
        success_url=reverse_lazy('usuarios_rbac:recuperar_enviado'),
    ), name='recuperar'),
    path('recuperar/enviado/', auth_views.PasswordResetDoneView.as_view(
        template_name='usuarios_rbac/recuperar_enviado.html',
    ), name='recuperar_enviado'),
    path('recuperar/<uidb64>/<token>/', auth_views.PasswordResetConfirmView.as_view(
        template_name='usuarios_rbac/recuperar_nueva.html',
        success_url=reverse_lazy('usuarios_rbac:recuperar_listo'),
    ), name='recuperar_confirmar'),
    path('recuperar/listo/', auth_views.PasswordResetCompleteView.as_view(
        template_name='usuarios_rbac/recuperar_listo.html',
    ), name='recuperar_listo'),
]
