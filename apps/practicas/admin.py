from django.contrib import admin

from .models import Documento, ExpedientePractica


@admin.register(ExpedientePractica)
class ExpedientePracticaAdmin(admin.ModelAdmin):
    list_display = ('id_practica', 'estudiante', 'convenio', 'estado_practica',
                    'horas_acumuladas_aprobadas', 'horas_totales_requeridas')
    list_filter = ('estado_practica',)


@admin.register(Documento)
class DocumentoAdmin(admin.ModelAdmin):
    list_display = ('id_documento', 'practica', 'tipo_documento', 'nombre_archivo', 'estado_revision', 'fecha_carga')
    list_filter = ('estado_revision',)
