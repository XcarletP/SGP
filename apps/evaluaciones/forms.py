from decimal import Decimal

from django import forms
from django.conf import settings


class EvaluacionForm(forms.Form):
    """Pauta de evaluación (laboral o académica)."""

    calificacion = forms.DecimalField(
        label='Calificación', max_digits=4, decimal_places=1,
        min_value=Decimal(str(settings.SGP_NOTA_MINIMA)), max_value=Decimal(str(settings.SGP_NOTA_MAXIMA)),
        widget=forms.NumberInput(attrs={'step': '0.1'}),
        help_text=f'Escala de {settings.SGP_NOTA_MINIMA} a {settings.SGP_NOTA_MAXIMA}.',
    )
    observaciones = forms.CharField(
        label='Observaciones y retroalimentación', required=False, max_length=4000,
        widget=forms.Textarea(attrs={'rows': 5}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for campo in self.fields.values():
            campo.widget.attrs.setdefault('class', 'campo')
        self.fields['calificacion'].widget.attrs['required'] = 'required'
        self.fields['calificacion'].widget.attrs['aria-required'] = 'true'
