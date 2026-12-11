from django.db import models
from django.utils import timezone


class Empresa(models.Model):
    """Tabla 3 del informe EVA 2."""

    id_empresa = models.AutoField(primary_key=True)
    razon_social = models.CharField(max_length=200)
    rut_empresa = models.CharField(max_length=12, unique=True)
    direccion = models.CharField(max_length=200, null=True, blank=True)
    correo_contacto = models.EmailField(max_length=150, null=True, blank=True)
    telefono_contacto = models.CharField(max_length=20, null=True, blank=True)

    class Meta:
        db_table = 'empresas'
        ordering = ['razon_social']

    def __str__(self):
        return self.razon_social


class Convenio(models.Model):
    """Tabla 4 del informe EVA 2."""

    VIGENTE = 'Vigente'
    VENCIDO = 'Vencido'
    ESTADOS = [(VIGENTE, 'Vigente'), (VENCIDO, 'Vencido')]

    id_convenio = models.AutoField(primary_key=True)
    empresa = models.ForeignKey(Empresa, on_delete=models.PROTECT, db_column='id_empresa', related_name='convenios')
    fecha_inicio = models.DateField()
    fecha_termino = models.DateField()
    estado_convenio = models.CharField(max_length=10, choices=ESTADOS)
    cupos_disponibles = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = 'convenios'
        ordering = ['empresa__razon_social', '-fecha_termino']
        constraints = [
            models.CheckConstraint(name='ck_convenio_fechas', condition=models.Q(fecha_termino__gte=models.F('fecha_inicio'))),
        ]

    def __str__(self):
        return f'{self.empresa.razon_social} ({self.fecha_inicio:%d/%m/%Y} - {self.fecha_termino:%d/%m/%Y})'

    @property
    def esta_vigente(self):
        hoy = timezone.localdate()
        return self.estado_convenio == self.VIGENTE and self.fecha_inicio <= hoy <= self.fecha_termino

    @property
    def esta_habilitado(self):
        """RN01: la empresa puede recibir practicantes si el convenio está vigente y tiene cupos."""
        return self.esta_vigente and self.cupos_disponibles > 0


class SupervisorEmpresarial(models.Model):
    """Tabla 5 del informe EVA 2. No tiene cuenta institucional: accede por token."""

    id_supervisor_empresarial = models.AutoField(primary_key=True)
    empresa = models.ForeignKey(Empresa, on_delete=models.PROTECT, db_column='id_empresa', related_name='supervisores')
    nombre_completo = models.CharField(max_length=150)
    correo = models.EmailField(max_length=150)
    telefono = models.CharField(max_length=20, null=True, blank=True)

    class Meta:
        db_table = 'supervisores_empresariales'
        ordering = ['nombre_completo']
        verbose_name = 'supervisor empresarial'
        verbose_name_plural = 'supervisores empresariales'

    def __str__(self):
        return f'{self.nombre_completo} - {self.empresa.razon_social}'
