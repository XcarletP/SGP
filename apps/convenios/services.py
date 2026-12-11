"""Reglas de negocio de convenios (RN01)."""
from django.core.exceptions import ValidationError
from django.utils import timezone

from .models import Convenio

MENSAJE_CONVENIO_INACTIVO = 'La empresa seleccionada no cuenta con un convenio activo. Contacte a Secretaría.'
MENSAJE_SIN_CUPOS = 'La empresa seleccionada no tiene cupos disponibles en su convenio. Contacte a Secretaría.'


def convenios_habilitados():
    """Convenios que hoy pueden recibir practicantes: vigentes, dentro de fechas y con cupos."""
    hoy = timezone.localdate()
    return (
        Convenio.objects.select_related('empresa')
        .filter(estado_convenio=Convenio.VIGENTE, fecha_inicio__lte=hoy, fecha_termino__gte=hoy, cupos_disponibles__gt=0)
    )


def validar_convenio_habilitado(convenio):
    """Lanza ValidationError si el convenio no cumple RN01."""
    if not convenio.esta_vigente:
        raise ValidationError(MENSAJE_CONVENIO_INACTIVO, code='convenio_inactivo')
    if convenio.cupos_disponibles <= 0:
        raise ValidationError(MENSAJE_SIN_CUPOS, code='sin_cupos')
