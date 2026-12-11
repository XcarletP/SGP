from django.urls import path

from . import views

app_name = 'bitacoras'

urlpatterns = [
    path('mis-bitacoras/', views.mis_bitacoras, name='mis_bitacoras'),
    path('mis-bitacoras/nueva/', views.nueva_bitacora, name='nueva'),
    path('mis-bitacoras/<int:id_bitacora>/corregir/', views.corregir_bitacora, name='corregir'),
]
