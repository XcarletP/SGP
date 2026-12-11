# SGP
## Sistema de Gestión y Seguimiento de Prácticas Profesionales

Proyecto académico desarrollado en el marco de la asignatura Proyecto Integrado de Ingeniería en Informática de INACAP.

### Descripción
Sistema web orientado a centralizar y gestionar el proceso de prácticas profesionales, facilitando el seguimiento de estudiantes, la administración de empresas y convenios, el registro de bitácoras y las evaluaciones correspondientes.

### Tecnologías
- Python 3.12 / Django 5.2
- MySQL 8.0 (datos transaccionales)
- MongoDB 7.0 (auditoría, colección `audit_logs`)
- Redis + Celery (correos en segundo plano y tareas programadas)
- Nginx + Gunicorn (HTTPS con TLS 1.3)
- Docker Compose
- HTML, CSS y JavaScript

### Puesta en marcha (Docker)

Requisitos: Docker Desktop (Windows/Mac) o Docker Engine con el plugin Compose (Linux).

```bash
# 1. Crear el archivo de variables (no se sube al repositorio)
cp .env.example .env        # en PowerShell: Copy-Item .env.example .env
#    Completar en .env las claves y contraseñas.

# 2. Construir y levantar todos los servicios
docker compose up -d --build

# 3. Cargar los datos semilla (usuarios de prueba por rol, empresas, convenios y prácticas)
docker compose exec web python manage.py cargar_datos_semilla

# 4. Abrir el sistema
#    https://localhost   (el certificado es autofirmado: aceptar la advertencia del navegador)
```

El comando del paso 3 muestra en pantalla los enlaces de prueba del Supervisor Empresarial
(se muestran una sola vez). Para obtener enlaces nuevos:

```bash
docker compose exec web python manage.py cargar_datos_semilla --solo-enlaces
```

Los correos (enlaces de validación, recuperación de contraseña) se escriben en los logs:

```bash
docker compose logs -f worker web
```

### Pruebas automáticas (casos CP-01 a CP-12)

```bash
docker compose exec web python manage.py test tests
```

### Estructura

| Carpeta | Contenido |
|---|---|
| `apps/usuarios_rbac` | Usuarios, roles, RBAC (decorador `rol_requerido`), tokens de acceso externo, inicio de sesión, datos semilla |
| `apps/convenios` | Empresas, convenios y supervisores empresariales (RF03, RN01) |
| `apps/practicas` | Solicitud, validación y expediente de práctica (RF01, RF02, RF04) |
| `apps/bitacoras` | Bitácoras diarias y validación externa por token (RF05, RF06, RN02, RN04) |
| `apps/evaluaciones` | Evaluación laboral y académica, visación final (RF07, RF08, RF11, RN07) |
| `apps/alertas_dashboard` | Auditoría en MongoDB (`audit_logs`). Dashboard y alertas: Incremento 2 |
| `docker/` | Configuración de Nginx, inicialización de MySQL y MongoDB, punto de entrada |
| `tests/` | Pruebas automáticas de los casos del plan de pruebas |
| `docs/` | Cambios declarados respecto del diseño EVA 2 |

### Equipo de desarrollo
Nousark Technologies

### Institución
INACAP
