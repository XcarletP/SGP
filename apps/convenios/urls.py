from django.urls import path

from . import views

app_name = 'convenios'

urlpatterns = [
    # Ruta usada en el caso de prueba CP-08 del informe
    path('convenios/gestionar/', views.convenios, name='convenios'),
    path('convenios/nuevo/', views.convenio_form, name='nuevo_convenio'),
    path('convenios/<int:id_convenio>/editar/', views.convenio_form, name='editar_convenio'),
    path('empresas/', views.empresas, name='empresas'),
    path('empresas/nueva/', views.empresa_form, name='nueva_empresa'),
    path('empresas/<int:id_empresa>/editar/', views.empresa_form, name='editar_empresa'),
    path('supervisores/', views.supervisores, name='supervisores'),
    path('supervisores/nuevo/', views.supervisor_form, name='nuevo_supervisor'),
    path('supervisores/<int:id_supervisor>/editar/', views.supervisor_form, name='editar_supervisor'),
]
