from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

from apps.alertas_dashboard.services import registrar_evento

from .models import TokenAcceso


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def enviar_correo_tarea(self, asunto, mensaje, destinatarios):
    """Envío de correo en segundo plano con reintentos (riesgo R-05 del informe)."""
    try:
        send_mail(asunto, mensaje, settings.DEFAULT_FROM_EMAIL, destinatarios)
    except Exception as error:
        raise self.retry(exc=error)


@shared_task
def revocar_tokens_expirados():
    """Tarea programada: marca como revocados los tokens vencidos que no se usaron."""
    vencidos = TokenAcceso.objects.filter(
        revocado=False, fecha_uso__isnull=True, fecha_expiracion__lte=timezone.now()
    )
    ids = list(vencidos.values_list('id_token', flat=True))
    vencidos.update(revocado=True)
    if ids:
        registrar_evento(
            'TOKENS_EXPIRADOS_REVOCADOS',
            actor={'tipo': 'Sistema'},
            detalle={'cantidad': len(ids), 'ids_token': ids},
            mecanismo='TAREA_PROGRAMADA',
        )
    return len(ids)
