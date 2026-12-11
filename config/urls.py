from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    # Inicio de sesión, cierre de sesión y redirección según rol
    path('', include('apps.usuarios_rbac.urls')),
    # Secretaría: empresas, convenios y supervisores (RF03)
    path('secretaria/', include('apps.convenios.urls')),
    # Solicitudes y expedientes de práctica (RF01, RF02, RF04)
    path('practicas/', include('apps.practicas.urls')),
    # Bitácoras del estudiante (RF05)
    path('bitacoras/', include('apps.bitacoras.urls')),
    # Seguimiento docente, evaluaciones y visación final (RF07, RF08, RF11)
    path('evaluaciones/', include('apps.evaluaciones.urls')),
    # Acceso externo del Supervisor Empresarial mediante token (RF06, RF08)
    path('externo/', include('apps.bitacoras.urls_externo')),
    # Consulta de auditoría (MongoDB)
    path('auditoria/', include('apps.alertas_dashboard.urls')),
]
