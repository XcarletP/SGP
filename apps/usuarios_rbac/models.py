from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.utils import timezone


class Rol(models.Model):
    """Tabla 1 del informe EVA 2: perfiles institucionales."""

    ESTUDIANTE = 'Estudiante'
    SECRETARIA = 'Secretaría'
    DOCENTE = 'DocenteSupervisor'
    JEFE_CARRERA = 'JefeCarrera'
    NOMBRES = [ESTUDIANTE, SECRETARIA, DOCENTE, JEFE_CARRERA]

    id_rol = models.AutoField(primary_key=True)
    nombre_rol = models.CharField(max_length=50, unique=True)
    descripcion = models.CharField(max_length=200, null=True, blank=True)

    class Meta:
        db_table = 'roles'
        verbose_name = 'rol'
        verbose_name_plural = 'roles'

    def __str__(self):
        return self.nombre_rol


class UsuarioManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, correo, password=None, **campos):
        if not correo:
            raise ValueError('El correo es obligatorio.')
        if not campos.get('rol'):
            raise ValueError('El usuario debe tener un rol asignado.')
        usuario = self.model(correo=self.normalize_email(correo).lower(), **campos)
        usuario.set_password(password)  # se guarda como hash Argon2, nunca en texto plano
        usuario.save(using=self._db)
        return usuario

    def create_superuser(self, correo, password=None, **campos):
        # Cuenta técnica para el panel /admin/ (mantenimiento). Se le asigna el rol Secretaría.
        campos.setdefault('rol', Rol.objects.get_or_create(nombre_rol=Rol.SECRETARIA)[0])
        campos['is_staff'] = True
        campos['is_superuser'] = True
        return self.create_user(correo, password, **campos)


class Usuario(AbstractBaseUser, PermissionsMixin):
    """Tabla 2 del informe EVA 2: cuentas institucionales."""

    id_usuario = models.AutoField(primary_key=True)
    rol = models.ForeignKey(Rol, on_delete=models.PROTECT, db_column='id_rol', related_name='usuarios')
    rut = models.CharField(max_length=12, unique=True)
    nombre_completo = models.CharField(max_length=150)
    correo = models.EmailField(max_length=150, unique=True)
    # Django guarda aquí el hash de la contraseña (columna password_hash del informe)
    password = models.CharField('contraseña', max_length=255, db_column='password_hash')
    is_active = models.BooleanField('activo', default=True, db_column='activo')
    # Solo para la cuenta técnica de /admin/ (no es un rol del negocio)
    is_staff = models.BooleanField(default=False)

    objects = UsuarioManager()

    USERNAME_FIELD = 'correo'
    EMAIL_FIELD = 'correo'
    REQUIRED_FIELDS = ['rut', 'nombre_completo']

    class Meta:
        db_table = 'usuarios'
        verbose_name = 'usuario'
        verbose_name_plural = 'usuarios'

    def __str__(self):
        return f'{self.nombre_completo} ({self.rol.nombre_rol})'

    def tiene_rol(self, *nombres_rol):
        return self.is_authenticated and self.rol_id is not None and self.rol.nombre_rol in nombres_rol

    @property
    def es_estudiante(self):
        return self.tiene_rol(Rol.ESTUDIANTE)

    @property
    def es_secretaria(self):
        return self.tiene_rol(Rol.SECRETARIA)

    @property
    def es_docente(self):
        return self.tiene_rol(Rol.DOCENTE)

    @property
    def es_jefe_carrera(self):
        return self.tiene_rol(Rol.JEFE_CARRERA)


class TokenAcceso(models.Model):
    """Tabla 10 del informe EVA 2: enlaces de un solo uso para el Supervisor Empresarial.

    Se guarda solo el hash SHA-256 del token; el valor real viaja únicamente en el enlace.
    """

    TIPO_VALIDACION_BITACORA = 'ValidacionBitacora'
    TIPO_EVALUACION_LABORAL = 'EvaluacionLaboral'
    TIPOS = [
        (TIPO_VALIDACION_BITACORA, 'Validación de bitácora'),
        (TIPO_EVALUACION_LABORAL, 'Evaluación laboral'),
    ]

    id_token = models.AutoField(primary_key=True)
    practica = models.ForeignKey(
        'practicas.ExpedientePractica', on_delete=models.PROTECT, db_column='id_practica', related_name='tokens'
    )
    # Token asociado a una bitácora específica (CP-12). Vacío para el token de evaluación laboral.
    bitacora = models.ForeignKey(
        'bitacoras.BitacoraAsistencia', on_delete=models.PROTECT, db_column='id_bitacora',
        null=True, blank=True, related_name='tokens'
    )
    supervisor_empresarial = models.ForeignKey(
        'convenios.SupervisorEmpresarial', on_delete=models.PROTECT, db_column='id_supervisor_empresarial',
        related_name='tokens'
    )
    tipo = models.CharField(max_length=30, choices=TIPOS)
    token_hash = models.CharField(max_length=255, unique=True)
    fecha_creacion = models.DateTimeField(default=timezone.now)
    fecha_expiracion = models.DateTimeField()
    fecha_uso = models.DateTimeField(null=True, blank=True)
    revocado = models.BooleanField(default=False)

    class Meta:
        db_table = 'tokens_acceso'
        verbose_name = 'token de acceso'
        verbose_name_plural = 'tokens de acceso'
        constraints = [
            # Un token de bitácora debe apuntar a una bitácora; uno de evaluación, no.
            models.CheckConstraint(
                name='ck_token_tipo_bitacora',
                condition=(
                    models.Q(tipo='ValidacionBitacora', bitacora__isnull=False)
                    | models.Q(tipo='EvaluacionLaboral', bitacora__isnull=True)
                ),
            ),
        ]

    def __str__(self):
        return f'Token {self.id_token} ({self.get_tipo_display()})'

    @property
    def esta_vigente(self):
        return not self.revocado and self.fecha_uso is None and self.fecha_expiracion > timezone.now()
