from django.conf import settings
from django.db import models


class EvaluacionDesempeno(models.Model):
    """Tabla 9 del informe EVA 2: evaluación laboral (Supervisor Empresarial) y académica (Docente)."""

    LABORAL = 'Laboral'
    ACADEMICA = 'Académica'
    TIPOS = [(LABORAL, 'Laboral'), (ACADEMICA, 'Académica')]
    PENDIENTE = 'Pendiente'
    COMPLETADA = 'Completada'
    ESTADOS = [(PENDIENTE, 'Pendiente'), (COMPLETADA, 'Completada')]

    id_evaluacion = models.AutoField(primary_key=True)
    practica = models.ForeignKey(
        'practicas.ExpedientePractica', on_delete=models.PROTECT, db_column='id_practica', related_name='evaluaciones'
    )
    evaluador_usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, db_column='id_evaluador_usuario',
        null=True, blank=True, related_name='evaluaciones_realizadas'
    )
    evaluador_empresarial = models.ForeignKey(
        'convenios.SupervisorEmpresarial', on_delete=models.PROTECT, db_column='id_evaluador_empresarial',
        null=True, blank=True, related_name='evaluaciones_realizadas'
    )
    tipo_evaluacion = models.CharField(max_length=10, choices=TIPOS)
    calificacion = models.DecimalField(max_digits=4, decimal_places=2, null=True, blank=True)
    observaciones = models.TextField(null=True, blank=True)
    estado_evaluacion = models.CharField(max_length=10, choices=ESTADOS, default=PENDIENTE)
    fecha_evaluacion = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'evaluaciones_desempeno'
        verbose_name = 'evaluación de desempeño'
        verbose_name_plural = 'evaluaciones de desempeño'
        constraints = [
            # Regla del informe (nota de la tabla 9): exactamente un evaluador según el tipo
            models.CheckConstraint(
                name='ck_evaluacion_evaluador_segun_tipo',
                condition=(
                    models.Q(tipo_evaluacion='Académica', evaluador_usuario__isnull=False,
                             evaluador_empresarial__isnull=True)
                    | models.Q(tipo_evaluacion='Laboral', evaluador_empresarial__isnull=False,
                               evaluador_usuario__isnull=True)
                ),
            ),
            # Una evaluación de cada tipo por expediente
            models.UniqueConstraint(fields=['practica', 'tipo_evaluacion'], name='uq_evaluacion_practica_tipo'),
        ]

    def __str__(self):
        return f'Evaluación {self.tipo_evaluacion} - expediente {self.practica_id}'
