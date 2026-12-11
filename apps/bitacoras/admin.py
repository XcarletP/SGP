from django.contrib import admin

from .models import BitacoraAsistencia


@admin.register(BitacoraAsistencia)
class BitacoraAsistenciaAdmin(admin.ModelAdmin):
    list_display = ('id_bitacora', 'practica', 'fecha', 'horas_registradas', 'estado_validacion', 'fecha_validacion')
    list_filter = ('estado_validacion',)
