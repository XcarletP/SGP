from django.contrib import admin

from .models import EvaluacionDesempeno


@admin.register(EvaluacionDesempeno)
class EvaluacionDesempenoAdmin(admin.ModelAdmin):
    list_display = ('id_evaluacion', 'practica', 'tipo_evaluacion', 'calificacion', 'estado_evaluacion',
                    'fecha_evaluacion')
    list_filter = ('tipo_evaluacion', 'estado_evaluacion')
