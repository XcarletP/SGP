import os
from pathlib import Path

from celery.schedules import crontab
from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

# Ruta raíz del proyecto
BASE_DIR = Path(__file__).resolve().parent.parent

# Carga las variables del archivo .env local (en Docker llegan como variables de entorno)
load_dotenv(BASE_DIR / '.env')


def env_bool(nombre, por_defecto='False'):
    return os.getenv(nombre, por_defecto).strip().lower() in ('1', 'true', 'yes', 'si', 'sí')


def env_lista(nombre, por_defecto=''):
    return [valor.strip() for valor in os.getenv(nombre, por_defecto).split(',') if valor.strip()]


# Configuración básica del entorno
DEBUG = env_bool('DJANGO_DEBUG', 'False')
SECRET_KEY = os.getenv('DJANGO_SECRET_KEY', '')
if not SECRET_KEY:
    if DEBUG:
        SECRET_KEY = 'clave-respaldo-solo-desarrollo'
    else:
        # Sin clave secreta no se levanta en modo producción (secretos fuera del repositorio)
        raise ImproperlyConfigured('Debe definir DJANGO_SECRET_KEY en las variables de entorno.')

ALLOWED_HOSTS = env_lista('DJANGO_ALLOWED_HOSTS', '127.0.0.1,localhost')
CSRF_TRUSTED_ORIGINS = env_lista('DJANGO_CSRF_TRUSTED_ORIGINS', 'https://localhost')

# Aplicaciones separadas por origen para mantener claridad
DJANGO_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
]

THIRD_PARTY_APPS = []

LOCAL_APPS = [
    'apps.usuarios_rbac',
    'apps.convenios',
    'apps.practicas',
    'apps.bitacoras',
    'apps.evaluaciones',
    'apps.alertas_dashboard',
]

INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    # Evita que páginas con datos privados queden en caché del navegador
    'apps.usuarios_rbac.middleware.SinCacheAutenticadoMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'apps.usuarios_rbac.context_processors.menu_por_rol',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'

# Persistencia relacional transaccional (MySQL 8.0)
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.mysql',
        'NAME': os.getenv('DB_NAME', 'sgp_itp_db'),
        'USER': os.getenv('DB_USER', 'sgp_user'),
        'PASSWORD': os.getenv('DB_PASSWORD', ''),
        'HOST': os.getenv('DB_HOST', '127.0.0.1'),
        'PORT': os.getenv('DB_PORT', '3306'),
        'OPTIONS': {
            'charset': 'utf8mb4',
            'init_command': "SET sql_mode='STRICT_TRANS_TABLES'",
        },
        'TEST': {
            'CHARSET': 'utf8mb4',
            'COLLATION': 'utf8mb4_unicode_ci',
        },
    }
}

# Modelo de usuario propio (tabla "usuarios" del informe EVA 2)
AUTH_USER_MODEL = 'usuarios_rbac.Usuario'
LOGIN_URL = 'usuarios_rbac:login'
LOGIN_REDIRECT_URL = 'usuarios_rbac:inicio'
LOGOUT_REDIRECT_URL = 'usuarios_rbac:login'

# Argon2 como algoritmo prioritario para contraseñas
PASSWORD_HASHERS = [
    'django.contrib.auth.hashers.Argon2PasswordHasher',
    'django.contrib.auth.hashers.PBKDF2PasswordHasher',
    'django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher',
    'django.contrib.auth.hashers.BCryptSHA256PasswordHasher',
]

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator', 'OPTIONS': {'min_length': 8}},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

# Configuración regional para Chile
LANGUAGE_CODE = 'es-cl'
TIME_ZONE = 'America/Santiago'
USE_I18N = True
USE_TZ = True

# Archivos estáticos (Nginx los entrega desde STATIC_ROOT)
STATIC_URL = 'static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'

# Archivos subidos (carta de aceptación). No se publican por Nginx:
# se descargan por una vista que valida permisos.
MEDIA_URL = '/media/'
MEDIA_ROOT = Path(os.getenv('DJANGO_MEDIA_ROOT', str(BASE_DIR / 'media')))
SGP_MAX_UPLOAD_MB = int(os.getenv('SGP_MAX_UPLOAD_MB', '5'))
SGP_EXTENSIONES_DOCUMENTOS = ['pdf', 'jpg', 'jpeg', 'png']
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Seguridad de cookies, sesiones y cabeceras HTTP
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Lax'
CSRF_COOKIE_SAMESITE = 'Lax'
SESSION_COOKIE_SECURE = env_bool('DJANGO_COOKIES_SEGURAS', 'True')
CSRF_COOKIE_SECURE = SESSION_COOKIE_SECURE
SESSION_COOKIE_AGE = int(os.getenv('DJANGO_SESION_SEGUNDOS', '1800'))  # sesión vence por inactividad
SESSION_SAVE_EVERY_REQUEST = True
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
SECURE_BROWSER_XSS_FILTER = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = 'strict-origin'  # solo envía el dominio: el token del enlace externo no se filtra y el navegador manda un Origin válido para CSRF
X_FRAME_OPTIONS = 'DENY'
# Nginx termina HTTPS y avisa a Django con esta cabecera
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
SGP_USAR_IP_PROXY = env_bool('SGP_USAR_IP_PROXY', 'True')

# Parámetros para MongoDB (auditoría) y Redis (cola de Celery)
MONGO_URI = os.getenv('MONGO_URI', 'mongodb://127.0.0.1:27017/')
MONGO_DB_NAME = os.getenv('MONGO_DB_NAME', 'sgp_itp_audit')
SGP_AUDITORIA_HABILITADA = env_bool('SGP_AUDITORIA_HABILITADA', 'True')

CELERY_BROKER_URL = os.getenv('REDIS_URL', 'redis://127.0.0.1:6379/0')
CELERY_TASK_IGNORE_RESULT = True
CELERY_TIMEZONE = TIME_ZONE
CELERY_BEAT_SCHEDULE = {
    # Detección de tokens expirados (vista de procesos del informe, sección 4.4)
    'revocar-tokens-expirados': {
        'task': 'apps.usuarios_rbac.tasks.revocar_tokens_expirados',
        'schedule': crontab(hour=3, minute=0),
    },
}
# Si es True, los correos se envían en el mismo proceso (sin pasar por Celery)
SGP_ENVIO_SINCRONO = env_bool('SGP_ENVIO_SINCRONO', 'False')

# Correo: en este despliegue el correo se escribe en la consola/logs (decisión del equipo).
EMAIL_BACKEND = os.getenv('DJANGO_EMAIL_BACKEND', 'django.core.mail.backends.console.EmailBackend')
DEFAULT_FROM_EMAIL = os.getenv('DJANGO_DEFAULT_FROM_EMAIL', 'no-responder@itp.cl')

# Reglas de negocio parametrizadas
SGP_URL_SITIO = os.getenv('SGP_URL_SITIO', 'https://localhost').rstrip('/')
SGP_TOKEN_VIGENCIA_DIAS = 8  # RN04: el enlace externo vence a los 8 días
_tope = os.getenv('SGP_TOPE_HORAS_DIARIAS', '').strip()
SGP_TOPE_HORAS_DIARIAS = float(_tope) if _tope else None  # RN02: tope diario (vacío = sin tope adicional)
# Escala de calificaciones de las pautas (el informe no la fija: valor a confirmar por el equipo)
SGP_NOTA_MINIMA = float(os.getenv('SGP_NOTA_MINIMA', '1.0'))
SGP_NOTA_MAXIMA = float(os.getenv('SGP_NOTA_MAXIMA', '7.0'))

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {'consola': {'class': 'logging.StreamHandler'}},
    'root': {'handlers': ['consola'], 'level': os.getenv('DJANGO_LOG_LEVEL', 'INFO')},
}
