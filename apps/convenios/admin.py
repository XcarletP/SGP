from django.contrib import admin

from .models import Convenio, Empresa, SupervisorEmpresarial


@admin.register(Empresa)
class EmpresaAdmin(admin.ModelAdmin):
    list_display = ('id_empresa', 'razon_social', 'rut_empresa', 'correo_contacto')
    search_fields = ('razon_social', 'rut_empresa')


@admin.register(Convenio)
class ConvenioAdmin(admin.ModelAdmin):
    list_display = ('id_convenio', 'empresa', 'fecha_inicio', 'fecha_termino', 'estado_convenio', 'cupos_disponibles')
    list_filter = ('estado_convenio',)


@admin.register(SupervisorEmpresarial)
class SupervisorEmpresarialAdmin(admin.ModelAdmin):
    list_display = ('id_supervisor_empresarial', 'nombre_completo', 'empresa', 'correo')
    search_fields = ('nombre_completo', 'correo')
