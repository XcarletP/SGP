from decimal import Decimal

from django import forms


class BitacoraForm(forms.Form):
    """Registro diario de asistencia y actividades (RF05)."""

    fecha = forms.DateField(label='Fecha de la jornada', widget=forms.DateInput(attrs={'type': 'date'}))
    hora_entrada = forms.TimeField(label='Hora de entrada', widget=forms.TimeInput(attrs={'type': 'time'}))
    hora_salida = forms.TimeField(label='Hora de salida', widget=forms.TimeInput(attrs={'type': 'time'}))
    horas_registradas = forms.DecimalField(
        label='Horas trabajadas', max_digits=4, decimal_places=2, min_value=Decimal('0.5'), max_value=Decimal('24'),
        widget=forms.NumberInput(attrs={'step': '0.5'}),
    )
    actividades_detalle = forms.CharField(
        label='Actividades realizadas', min_length=10, max_length=4000,
        widget=forms.Textarea(attrs={'rows': 6}),
    )

    def __init__(self, *args, fecha_bloqueada=False, **kwargs):
        super().__init__(*args, **kwargs)
        for campo in self.fields.values():
            campo.widget.attrs.setdefault('class', 'campo')
            campo.widget.attrs['required'] = 'required'
            campo.widget.attrs['aria-required'] = 'true'
        if fecha_bloqueada:
            # Al corregir una bitácora observada, la fecha no cambia
            self.fields['fecha'].disabled = True


class ValidacionExternaForm(forms.Form):
    """UI-04: decisión del Supervisor Empresarial."""

    decision = forms.ChoiceField(choices=[('aprobar', 'Aprobar'), ('rechazar', 'Rechazar')])
    observacion = forms.CharField(
        label='Motivo de observación', required=False, max_length=2000,
        widget=forms.Textarea(attrs={'rows': 4, 'class': 'campo'}),
    )
