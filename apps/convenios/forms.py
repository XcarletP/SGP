import re

from django import forms

from .models import Convenio, Empresa, SupervisorEmpresarial

PATRON_RUT = re.compile(r'^\d{7,8}-[\dkK]$')
PATRON_TELEFONO = re.compile(r'^\+?[\d\s]{8,15}$')


def rut_valido(rut):
    """Valida formato (sin puntos, con guion) y dígito verificador del RUT chileno."""
    if not PATRON_RUT.match(rut):
        return False
    numero, dv = rut.split('-')
    suma, factor = 0, 2
    for digito in reversed(numero):
        suma += int(digito) * factor
        factor = 2 if factor == 7 else factor + 1
    resto = 11 - (suma % 11)
    esperado = {11: '0', 10: 'K'}.get(resto, str(resto))
    return dv.upper() == esperado


class FormularioBase(forms.ModelForm):
    """Agrega atributos de accesibilidad y la clase CSS a todos los campos."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for nombre, campo in self.fields.items():
            campo.widget.attrs.setdefault('class', 'campo')
            if campo.required:
                campo.widget.attrs['required'] = 'required'
                campo.widget.attrs['aria-required'] = 'true'


def limpiar_telefono(valor):
    if valor and not PATRON_TELEFONO.match(valor):
        raise forms.ValidationError('Ingrese un teléfono válido (solo números, opcionalmente con +).')
    return valor


class EmpresaForm(FormularioBase):
    class Meta:
        model = Empresa
        fields = ['razon_social', 'rut_empresa', 'direccion', 'correo_contacto', 'telefono_contacto']
        labels = {
            'razon_social': 'Razón social',
            'rut_empresa': 'RUT empresa (sin puntos, con guion)',
            'direccion': 'Dirección',
            'correo_contacto': 'Correo de contacto',
            'telefono_contacto': 'Teléfono de contacto',
        }

    def clean_rut_empresa(self):
        rut = self.cleaned_data['rut_empresa'].strip().upper()
        if not rut_valido(rut):
            raise forms.ValidationError('El RUT no es válido. Use el formato 76543210-K.')
        return rut

    def clean_telefono_contacto(self):
        return limpiar_telefono(self.cleaned_data.get('telefono_contacto'))


class ConvenioForm(FormularioBase):
    class Meta:
        model = Convenio
        fields = ['empresa', 'fecha_inicio', 'fecha_termino', 'estado_convenio', 'cupos_disponibles']
        labels = {
            'empresa': 'Empresa',
            'fecha_inicio': 'Fecha de inicio de vigencia',
            'fecha_termino': 'Fecha de término de vigencia',
            'estado_convenio': 'Estado del convenio',
            'cupos_disponibles': 'Cupos disponibles',
        }
        widgets = {
            'fecha_inicio': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'fecha_termino': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
        }

    def clean(self):
        datos = super().clean()
        inicio, termino = datos.get('fecha_inicio'), datos.get('fecha_termino')
        if inicio and termino and termino < inicio:
            self.add_error('fecha_termino', 'La fecha de término no puede ser anterior a la de inicio.')
        return datos


class SupervisorForm(FormularioBase):
    class Meta:
        model = SupervisorEmpresarial
        fields = ['empresa', 'nombre_completo', 'correo', 'telefono']
        labels = {
            'empresa': 'Empresa',
            'nombre_completo': 'Nombre completo',
            'correo': 'Correo (aquí llegan los enlaces de validación)',
            'telefono': 'Teléfono',
        }

    def clean_telefono(self):
        return limpiar_telefono(self.cleaned_data.get('telefono'))
