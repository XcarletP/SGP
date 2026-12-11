from django.urls import path

from . import views

app_name = 'practicas'

urlpatterns = [
    path('estudiante/', views.panel_estudiante, name='panel_estudiante'),
    path('estudiante/solicitud/nueva/', views.nueva_solicitud, name='nueva_solicitud'),
    path('solicitudes/', views.solicitudes, name='solicitudes'),
    path('expedientes/<int:id_practica>/', views.expediente_detalle, name='expediente'),
    path('expedientes/<int:id_practica>/validar/', views.validar, name='validar'),
    path('expedientes/<int:id_practica>/rechazar/', views.rechazar, name='rechazar'),
    path('expedientes/<int:id_practica>/reenviar-enlace/', views.reenviar_enlace, name='reenviar_enlace'),
    path('documentos/<int:id_documento>/descargar/', views.descargar_documento, name='descargar_documento'),
]
