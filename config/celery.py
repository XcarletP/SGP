import os

from celery import Celery

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

app = Celery('sgp')
# Lee la configuración CELERY_* desde settings.py
app.config_from_object('django.conf:settings', namespace='CELERY')
# Busca tasks.py dentro de cada app instalada
app.autodiscover_tasks()
