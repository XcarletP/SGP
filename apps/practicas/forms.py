import os

from django import forms
from django.conf import settings

from apps.convenios.models import Convenio, SupervisorEmpresarial
from apps.convenios.services import convenios_habilitados
from apps.usuarios_rbac.models import Rol, Usuario


class SolicitudForm(forms.Form):
    """UI-02: solicitud de práctica del estudiante."""

    convenio = forms.TypedChoiceField(label='Empresa con convenio vigente', coerce=int)
    horas_totales_requeridas = forms.IntegerField(label='Horas totales requeridas', min_value=1, max_value=2000)
    fecha_inicio = forms.DateField(label='Fecha de inicio', widget=forms.DateInput(attrs={'type': 'date'}))
    fecha_termino = forms.DateField(label='Fecha de término', widget=forms.DateInput(attrs={'type': 'date'}))
    carta_aceptacion = forms.FileField(
        label='Carta de aceptación (PDF, JPG o PNG)',
        widget=forms.ClearableFileInput(attrs={'accept': '.pdf,.jpg,.jpeg,.png'}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Se muestra el catálogo con el estado de cada convenio. La regla RN01 la aplica
        # el servidor al guardar (services.crear_solicitud), no esta lista.
        habilitados = set(convenios_habilitados().values_list('id_convenio', flat=True))
        opciones = [('', 'Seleccione una empresa')]
        for convenio in Convenio.objects.select_related('empresa'):
            if convenio.id_convenio in habilitados:
                estado = f'cupos: {convenio.cupos_disponibles}'
            elif not convenio.esta_vigente:
                estado = 'convenio no vigente'
            else:
                estado = 'sin cupos'
            opciones.append((convenio.id_convenio, f'{convenio.empresa.razon_social} ({estado})'))
        self.fields['convenio'].choices = opciones
        for campo in self.fields.values():
            campo.widget.attrs.setdefault('class', 'campo')
            campo.widget.attrs['required'] = 'required'
            campo.widget.attrs['aria-required'] = 'true'

    def clean_carta_aceptacion(self):
        archivo = self.cleaned_data['carta_aceptacion']
        extension = os.path.splitext(archivo.name)[1].lower().lstrip('.')
        if extension not in settings.SGP_EXTENSIONES_DOCUMENTOS:
            raise forms.ValidationError('Formato no permitido. Adjunte un archivo PDF, JPG o PNG.')
        if archivo.size > settings.SGP_MAX_UPLOAD_MB * 1024 * 1024:
            raise forms.ValidationError(f'El archivo supera el máximo de {settings.SGP_MAX_UPLOAD_MB} MB.')
        return archivo

    def clean(self):
        datos = super().clean()
        inicio, termino = datos.get('fecha_inicio'), datos.get('fecha_termino')
        if inicio and termino and termino <= inicio:
            self.add_error('fecha_termino', 'La fecha de término debe ser posterior a la fecha de inicio.')
        return datos


class ValidarSolicitudForm(forms.Form):
    """HU03: asignación de Docente Supervisor y Supervisor Empresarial."""

    docente = forms.ModelChoiceField(label='Docente Supervisor', queryset=Usuario.objects.none())
    supervisor = forms.ModelChoiceField(label='Supervisor Empresarial', queryset=SupervisorEmpresarial.objects.none())

    def __init__(self, *args, expediente=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['docente'].queryset = Usuario.objects.filter(rol__nombre_rol=Rol.DOCENTE, is_active=True)
        self.fields['docente'].label_from_instance = lambda u: u.nombre_completo
        if expediente is not None:
            self.fields['supervisor'].queryset = SupervisorEmpresarial.objects.filter(
                empresa_id=expediente.convenio.empresa_id
            )
        self.fields['supervisor'].label_from_instance = lambda s: f'{s.nombre_completo} ({s.correo})'
        for campo in self.fields.values():
            campo.widget.attrs['class'] = 'campo'


class ObservacionForm(forms.Form):
    observacion = forms.CharField(
        label='Motivo u observación', widget=forms.Textarea(attrs={'rows': 3, 'class': 'campo'}), max_length=2000
    )
