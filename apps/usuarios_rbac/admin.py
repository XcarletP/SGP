from django.contrib import admin

from .models import Rol, TokenAcceso, Usuario


@admin.register(Rol)
class RolAdmin(admin.ModelAdmin):
    list_display = ('id_rol', 'nombre_rol', 'descripcion')


@admin.register(Usuario)
class UsuarioAdmin(admin.ModelAdmin):
    list_display = ('id_usuario', 'nombre_completo', 'correo', 'rut', 'rol', 'is_active')
    list_filter = ('rol', 'is_active')
    search_fields = ('nombre_completo', 'correo', 'rut')
    # La contraseña nunca se edita como texto: se cambia con el comando changepassword
    exclude = ('password', 'groups', 'user_permissions')


@admin.register(TokenAcceso)
class TokenAccesoAdmin(admin.ModelAdmin):
    list_display = ('id_token', 'tipo', 'practica', 'bitacora', 'fecha_expiracion', 'fecha_uso', 'revocado')
    list_filter = ('tipo', 'revocado')
    # El hash no se muestra en pantalla
    exclude = ('token_hash',)
    readonly_fields = ('practica', 'bitacora', 'supervisor_empresarial', 'tipo', 'fecha_creacion',
                       'fecha_expiracion', 'fecha_uso')
