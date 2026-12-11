from django.urls import path

from . import views

app_name = 'evaluaciones'

urlpatterns = [
    path('docente/', views.panel_docente, name='panel_docente'),
    path('docente/expedientes/<int:id_practica>/academica/', views.evaluacion_academica, name='academica'),
    path('jefatura/visacion/', views.visacion, name='visacion'),
    path('jefatura/expedientes/<int:id_practica>/visar/', views.visar, name='visar'),
]
