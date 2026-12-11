"""Rutas para el Supervisor Empresarial (sin cuenta, acceso por token de un solo uso)."""
from django.urls import path

from apps.evaluaciones import views as evaluaciones_views

from . import views

app_name = 'externo'

urlpatterns = [
    path('bitacoras/<int:id_bitacora>/<str:token>/', views.validar_bitacora_externa, name='validar_bitacora'),
    path('evaluacion/<int:id_practica>/<str:token>/', evaluaciones_views.evaluacion_laboral_externa,
         name='evaluacion_laboral'),
]
