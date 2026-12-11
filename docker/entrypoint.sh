#!/bin/sh
# Punto de entrada de la imagen SGP.
#   web    -> migra la base, junta archivos estáticos y levanta Gunicorn
#   worker -> Celery worker (envío de correos en segundo plano)
#   beat   -> Celery beat (tareas programadas)
#   otro   -> ejecuta el comando indicado (por ejemplo: python manage.py test)
set -e

case "$1" in
    web)
        # Las migraciones deben estar en el repositorio. Si faltan (primera vez) o se pide
        # explícitamente con SGP_AUTO_MAKEMIGRATIONS=True, se generan dentro del contenedor.
        if [ ! -f apps/usuarios_rbac/migrations/0001_initial.py ] || [ "${SGP_AUTO_MAKEMIGRATIONS:-False}" = "True" ]; then
            echo "AVISO: generando migraciones dentro del contenedor. Guárdelas en el repositorio (ver manual)."
            python manage.py makemigrations usuarios_rbac convenios practicas bitacoras evaluaciones --noinput
        fi
        echo "Aplicando migraciones en MySQL..."
        python manage.py migrate --noinput
        echo "Copiando archivos estáticos..."
        python manage.py collectstatic --noinput
        echo "Iniciando Gunicorn..."
        exec gunicorn config.wsgi:application \
            --bind 0.0.0.0:8000 \
            --workers "${GUNICORN_WORKERS:-3}" \
            --timeout 60
        ;;
    worker)
        exec celery -A config worker --loglevel=info
        ;;
    beat)
        exec celery -A config beat --loglevel=info --schedule /tmp/celerybeat-schedule
        ;;
    *)
        exec "$@"
        ;;
esac
