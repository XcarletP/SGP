from .models import Rol

# Menú lateral por rol. Ocultar opciones es solo comodidad visual:
# cada vista vuelve a validar el rol en el backend (decorador rol_requerido).
MENUS = {
    Rol.ESTUDIANTE: [
        ('Inicio', 'practicas:panel_estudiante'),
        ('Solicitar práctica', 'practicas:nueva_solicitud'),
        ('Mis bitácoras', 'bitacoras:mis_bitacoras'),
    ],
    Rol.SECRETARIA: [
        ('Solicitudes y expedientes', 'practicas:solicitudes'),
        ('Empresas', 'convenios:empresas'),
        ('Convenios', 'convenios:convenios'),
        ('Supervisores empresariales', 'convenios:supervisores'),
        ('Auditoría', 'auditoria:consulta'),
    ],
    Rol.DOCENTE: [
        ('Estudiantes asignados', 'evaluaciones:panel_docente'),
        ('Expedientes', 'practicas:solicitudes'),
    ],
    Rol.JEFE_CARRERA: [
        ('Visación final', 'evaluaciones:visacion'),
        ('Expedientes', 'practicas:solicitudes'),
        ('Convenios', 'convenios:convenios'),
        ('Auditoría', 'auditoria:consulta'),
    ],
}


def menu_por_rol(request):
    usuario = getattr(request, 'user', None)
    if usuario is None or not usuario.is_authenticated or usuario.rol_id is None:
        return {'menu_rol': [], 'rol_actual': None}
    return {'menu_rol': MENUS.get(usuario.rol.nombre_rol, []), 'rol_actual': usuario.rol.nombre_rol}
