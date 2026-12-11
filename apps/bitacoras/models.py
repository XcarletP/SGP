from django.db import models


class BitacoraAsistencia(models.Model):
    """Tabla 8 del informe EVA 2: registro diario de horas y actividades."""

    PENDIENTE = 'Pendiente'
    APROBADO = 'Aprobado'
    OBSERVADO = 'Observado'
    ESTADOS = [(PENDIENTE, 'Pendiente'), (APROBADO, 'Aprobado'), (OBSERVADO, 'Observado')]

    id_bitacora = models.AutoField(primary_key=True)
    practica = models.ForeignKey(
        'practicas.ExpedientePractica', on_delete=models.PROTECT, db_column='id_practica', related_name='bitacoras'
    )
    fecha = models.DateField()
    hora_entrada = models.TimeField(null=True, blank=True)
    hora_salida = models.TimeField(null=True, blank=True)
    horas_registradas = models.DecimalField(max_digits=4, decimal_places=2)
    actividades_detalle = models.TextField()
    estado_validacion = models.CharField(max_length=10, choices=ESTADOS, default=PENDIENTE)
    observacion_supervisor = models.TextField(null=True, blank=True)
    fecha_validacion = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'bitacoras_asistencia'
        ordering = ['-fecha']
        verbose_name = 'bitácora de asistencia'
        verbose_name_plural = 'bitácoras de asistencia'
        constraints = [
            # CP-11: una sola bitácora por expediente y fecha (también lo garantiza la base de datos)
            models.UniqueConstraint(fields=['practica', 'fecha'], name='uq_bitacora_practica_fecha'),
            models.CheckConstraint(
                name='ck_bitacora_horas', condition=models.Q(horas_registradas__gt=0, horas_registradas__lte=24)
            ),
        ]

    def __str__(self):
        return f'Bitácora {self.fecha:%d/%m/%Y} - expediente {self.practica_id}'
