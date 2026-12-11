from decimal import Decimal

from django.conf import settings
from django.db import models


class ExpedientePractica(models.Model):
    """Tabla 6 del informe EVA 2: ciclo de vida de la práctica."""

    SOLICITADA = 'Solicitada'
    VALIDADA = 'Validada'
    EN_CURSO = 'EnCurso'
    EN_CIERRE = 'EnCierre'
    APROBADA = 'Aprobada'
    REPROBADA = 'Reprobada'
    RECHAZADA = 'Rechazada'  # solicitud no aceptada por Secretaría (cambio declarado)
    ESTADOS = [
        (SOLICITADA, 'Solicitada'),
        (VALIDADA, 'Validada'),
        (EN_CURSO, 'En curso'),
        (EN_CIERRE, 'En cierre'),
        (APROBADA, 'Aprobada'),
        (REPROBADA, 'Reprobada'),
        (RECHAZADA, 'Solicitud rechazada'),
    ]
    # Un estudiante no puede tener otra práctica en alguno de estos estados (flujo 1 del informe)
    ESTADOS_ACTIVOS = [SOLICITADA, VALIDADA, EN_CURSO, EN_CIERRE]

    id_practica = models.AutoField(primary_key=True)
    estudiante = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, db_column='id_estudiante', related_name='practicas'
    )
    convenio = models.ForeignKey(
        'convenios.Convenio', on_delete=models.PROTECT, db_column='id_convenio', related_name='practicas'
    )
    # Se asignan cuando Secretaría valida la solicitud (HU03), por eso admiten vacío mientras está "Solicitada"
    docente = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, db_column='id_docente',
        null=True, blank=True, related_name='practicas_supervisadas'
    )
    supervisor_empresarial = models.ForeignKey(
        'convenios.SupervisorEmpresarial', on_delete=models.PROTECT, db_column='id_supervisor_empresarial',
        null=True, blank=True, related_name='practicas'
    )
    estado_practica = models.CharField(max_length=12, choices=ESTADOS, default=SOLICITADA)
    horas_totales_requeridas = models.PositiveIntegerField()
    horas_acumuladas_aprobadas = models.DecimalField(max_digits=6, decimal_places=2, default=Decimal('0'))
    fecha_inicio_practica = models.DateField()  # pedida en el flujo 1 y en UI-02
    fecha_termino_practica = models.DateField(null=True, blank=True)
    observacion = models.TextField(null=True, blank=True)  # motivo de rechazo o de la visación final

    class Meta:
        db_table = 'expedientes_practica'
        ordering = ['-id_practica']
        verbose_name = 'expediente de práctica'
        verbose_name_plural = 'expedientes de práctica'
        constraints = [
            models.CheckConstraint(name='ck_practica_horas_requeridas', condition=models.Q(horas_totales_requeridas__gt=0)),
            models.CheckConstraint(name='ck_practica_horas_aprobadas', condition=models.Q(horas_acumuladas_aprobadas__gte=0)),
        ]

    def __str__(self):
        return f'Expediente {self.id_practica} - {self.estudiante.nombre_completo}'

    @property
    def empresa(self):
        return self.convenio.empresa

    @property
    def porcentaje_avance(self):
        if not self.horas_totales_requeridas:
            return 0
        avance = float(self.horas_acumuladas_aprobadas) * 100 / self.horas_totales_requeridas
        return min(round(avance, 1), 100)

    @property
    def horas_completas(self):
        """RN: se exige el 100% de las horas requeridas."""
        return self.horas_acumuladas_aprobadas >= self.horas_totales_requeridas

    @property
    def esta_activa(self):
        return self.estado_practica in self.ESTADOS_ACTIVOS

    @property
    def permite_bitacoras(self):
        return self.estado_practica in (self.VALIDADA, self.EN_CURSO)


def ruta_documento(instancia, nombre_archivo):
    return f'documentos/practica_{instancia.practica_id}/{nombre_archivo}'


class Documento(models.Model):
    """Tabla 7 del informe EVA 2: antecedentes del expediente (por ejemplo, carta de aceptación)."""

    PENDIENTE = 'Pendiente'
    APROBADO = 'Aprobado'
    OBSERVADO = 'Observado'
    ESTADOS = [(PENDIENTE, 'Pendiente'), (APROBADO, 'Aprobado'), (OBSERVADO, 'Observado')]
    TIPO_CARTA = 'Carta de aceptación'

    id_documento = models.AutoField(primary_key=True)
    practica = models.ForeignKey(
        ExpedientePractica, on_delete=models.PROTECT, db_column='id_practica', related_name='documentos'
    )
    tipo_documento = models.CharField(max_length=80)
    nombre_archivo = models.CharField(max_length=200)
    ruta_archivo = models.FileField(upload_to=ruta_documento, max_length=500)
    fecha_carga = models.DateTimeField(auto_now_add=True)
    estado_revision = models.CharField(max_length=10, choices=ESTADOS, default=PENDIENTE)
    observacion = models.TextField(null=True, blank=True)

    class Meta:
        db_table = 'documentos'
        ordering = ['-fecha_carga']

    def __str__(self):
        return f'{self.tipo_documento} - expediente {self.practica_id}'
