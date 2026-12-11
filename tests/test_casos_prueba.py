"""Pruebas automáticas de los casos CP-01 a CP-12 del plan de pruebas (informe EVA 2, sección 10.1).

Ejecutar dentro de Docker:   docker compose exec web python manage.py test tests
CP-04 (autoguardado en LocalStorage) ocurre en el navegador: se verifica en forma manual (ver manual).
"""
import tempfile
from datetime import time, timedelta
from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.bitacoras.models import BitacoraAsistencia
from apps.convenios.models import Convenio, Empresa, SupervisorEmpresarial
from apps.evaluaciones.models import EvaluacionDesempeno
from apps.practicas.models import ExpedientePractica
from apps.usuarios_rbac import services as token_service
from apps.usuarios_rbac.models import Rol, TokenAcceso, Usuario

CLAVE = 'ClaveDePrueba2026'


@override_settings(SGP_AUDITORIA_HABILITADA=False, SGP_ENVIO_SINCRONO=True, MEDIA_ROOT=tempfile.mkdtemp(),
                   SESSION_COOKIE_SECURE=False, CSRF_COOKIE_SECURE=False)
class BaseSGP(TestCase):
    """Datos mínimos comunes a todos los casos."""

    @classmethod
    def setUpTestData(cls):
        cls.hoy = timezone.localdate()
        roles = {n: Rol.objects.create(nombre_rol=n) for n in Rol.NOMBRES}

        def usuario(rol, correo, rut):
            return Usuario.objects.create_user(correo=correo, password=CLAVE, rol=roles[rol], rut=rut,
                                               nombre_completo=correo.split('@')[0])

        cls.secretaria = usuario(Rol.SECRETARIA, 'secretaria@test.example', '11111111-1')
        cls.docente = usuario(Rol.DOCENTE, 'docente@test.example', '22222222-2')
        cls.jefe = usuario(Rol.JEFE_CARRERA, 'jefe@test.example', '33333333-3')
        cls.estudiante = usuario(Rol.ESTUDIANTE, 'estudiante@test.example', '44444444-4')
        cls.estudiante_activo = usuario(Rol.ESTUDIANTE, 'activo@test.example', '55555555-5')

        empresa = Empresa.objects.create(razon_social='Empresa Vigente', rut_empresa='76111111-6')
        empresa_vencida = Empresa.objects.create(razon_social='Empresa Vencida', rut_empresa='76222222-2')
        cls.convenio = Convenio.objects.create(empresa=empresa, fecha_inicio=cls.hoy - timedelta(days=30),
                                               fecha_termino=cls.hoy + timedelta(days=300),
                                               estado_convenio=Convenio.VIGENTE, cupos_disponibles=2)
        cls.convenio_vencido = Convenio.objects.create(empresa=empresa_vencida, fecha_inicio=cls.hoy - timedelta(days=400),
                                                       fecha_termino=cls.hoy - timedelta(days=1),
                                                       estado_convenio=Convenio.VENCIDO, cupos_disponibles=5)
        cls.supervisor = SupervisorEmpresarial.objects.create(empresa=empresa, nombre_completo='Supervisor',
                                                              correo='supervisor@test.example')
        cls.expediente = ExpedientePractica.objects.create(
            estudiante=cls.estudiante_activo, convenio=cls.convenio, docente=cls.docente,
            supervisor_empresarial=cls.supervisor, estado_practica=ExpedientePractica.EN_CURSO,
            horas_totales_requeridas=16, fecha_inicio_practica=cls.hoy - timedelta(days=20),
            fecha_termino_practica=cls.hoy + timedelta(days=60),
        )

    def entrar(self, usuario):
        self.client.force_login(usuario)

    def bitacora_pendiente(self, dias_atras=1, horas='8'):
        bitacora = BitacoraAsistencia.objects.create(
            practica=self.expediente, fecha=self.hoy - timedelta(days=dias_atras), hora_entrada=time(9),
            hora_salida=time(18), horas_registradas=Decimal(horas), actividades_detalle='Actividades de prueba',
        )
        _, token = token_service.generar_token(self.expediente, self.supervisor,
                                               TokenAcceso.TIPO_VALIDACION_BITACORA, bitacora=bitacora)
        return bitacora, token


class CP01SolicitudValida(BaseSGP):
    def test_crea_expediente_solicitado(self):
        self.entrar(self.estudiante)
        respuesta = self.client.post(reverse('practicas:nueva_solicitud'), {
            'convenio': self.convenio.id_convenio, 'horas_totales_requeridas': 360,
            'fecha_inicio': self.hoy.isoformat(), 'fecha_termino': (self.hoy + timedelta(days=90)).isoformat(),
            'carta_aceptacion': SimpleUploadedFile('carta.pdf', b'%PDF-1.4 prueba', content_type='application/pdf'),
        })
        self.assertRedirects(respuesta, reverse('practicas:panel_estudiante'))
        expediente = ExpedientePractica.objects.get(estudiante=self.estudiante)
        self.assertEqual(expediente.estado_practica, ExpedientePractica.SOLICITADA)
        self.assertEqual(expediente.documentos.count(), 1)


class CP02ConvenioNoHabilitado(BaseSGP):
    def test_bloquea_convenio_vencido(self):
        self.entrar(self.estudiante)
        respuesta = self.client.post(reverse('practicas:nueva_solicitud'), {
            'convenio': self.convenio_vencido.id_convenio, 'horas_totales_requeridas': 360,
            'fecha_inicio': self.hoy.isoformat(), 'fecha_termino': (self.hoy + timedelta(days=90)).isoformat(),
            'carta_aceptacion': SimpleUploadedFile('carta.pdf', b'%PDF-1.4 prueba', content_type='application/pdf'),
        })
        self.assertEqual(respuesta.status_code, 400)
        self.assertContains(respuesta, 'no cuenta con un convenio activo', status_code=400)
        self.assertFalse(ExpedientePractica.objects.filter(estudiante=self.estudiante).exists())

    def test_bloquea_convenio_sin_cupos(self):
        Convenio.objects.filter(pk=self.convenio.pk).update(cupos_disponibles=0)
        self.entrar(self.estudiante)
        respuesta = self.client.post(reverse('practicas:nueva_solicitud'), {
            'convenio': self.convenio.id_convenio, 'horas_totales_requeridas': 360,
            'fecha_inicio': self.hoy.isoformat(), 'fecha_termino': (self.hoy + timedelta(days=90)).isoformat(),
            'carta_aceptacion': SimpleUploadedFile('carta.pdf', b'%PDF-1.4 prueba', content_type='application/pdf'),
        })
        self.assertContains(respuesta, 'no tiene cupos disponibles', status_code=400)
        self.assertFalse(ExpedientePractica.objects.filter(estudiante=self.estudiante).exists())


class CP03RegistroBitacora(BaseSGP):
    def test_bitacora_queda_pendiente_y_no_suma_horas(self):
        self.entrar(self.estudiante_activo)
        respuesta = self.client.post(reverse('bitacoras:nueva'), {
            'fecha': self.hoy.isoformat(), 'hora_entrada': '09:00', 'hora_salida': '17:00',
            'horas_registradas': '8', 'actividades_detalle': 'Desarrollo de un módulo de reportes',
        })
        self.assertEqual(respuesta.status_code, 302)
        bitacora = BitacoraAsistencia.objects.get(practica=self.expediente, fecha=self.hoy)
        self.assertEqual(bitacora.estado_validacion, BitacoraAsistencia.PENDIENTE)
        self.expediente.refresh_from_db()
        self.assertEqual(self.expediente.horas_acumuladas_aprobadas, Decimal('0'))
        self.assertTrue(TokenAcceso.objects.filter(bitacora=bitacora, revocado=False).exists())


class CP05AprobacionBitacora(BaseSGP):
    def test_aprobacion_suma_horas_e_invalida_token(self):
        bitacora, token = self.bitacora_pendiente()
        url = reverse('externo:validar_bitacora', args=[bitacora.id_bitacora, token])
        self.assertEqual(self.client.get(url).status_code, 200)
        respuesta = self.client.post(url, {'decision': 'aprobar'})
        self.assertContains(respuesta, 'fue aprobada')
        bitacora.refresh_from_db()
        self.expediente.refresh_from_db()
        self.assertEqual(bitacora.estado_validacion, BitacoraAsistencia.APROBADO)
        self.assertEqual(self.expediente.horas_acumuladas_aprobadas, Decimal('8'))
        self.assertIsNotNone(TokenAcceso.objects.get(bitacora=bitacora).fecha_uso)


class CP06RechazoSinObservacion(BaseSGP):
    def test_exige_observacion_y_mantiene_pendiente(self):
        bitacora, token = self.bitacora_pendiente()
        url = reverse('externo:validar_bitacora', args=[bitacora.id_bitacora, token])
        respuesta = self.client.post(url, {'decision': 'rechazar', 'observacion': '   '})
        self.assertContains(respuesta, 'Debe ingresar el motivo', status_code=400)
        bitacora.refresh_from_db()
        self.assertEqual(bitacora.estado_validacion, BitacoraAsistencia.PENDIENTE)
        self.assertIsNone(TokenAcceso.objects.get(bitacora=bitacora).fecha_uso)
        # Con observación sí queda "Observado"
        self.client.post(url, {'decision': 'rechazar', 'observacion': 'Falta detallar las tareas'})
        bitacora.refresh_from_db()
        self.assertEqual(bitacora.estado_validacion, BitacoraAsistencia.OBSERVADO)


class CP07ReutilizacionToken(BaseSGP):
    def test_token_usado_no_permite_repetir(self):
        bitacora, token = self.bitacora_pendiente()
        url = reverse('externo:validar_bitacora', args=[bitacora.id_bitacora, token])
        self.client.post(url, {'decision': 'aprobar'})
        respuesta = self.client.get(url)
        self.assertContains(respuesta, 'expirado o ya fue utilizado', status_code=410)
        respuesta = self.client.post(url, {'decision': 'rechazar', 'observacion': 'otra vez'})
        self.assertEqual(respuesta.status_code, 410)
        bitacora.refresh_from_db()
        self.assertEqual(bitacora.estado_validacion, BitacoraAsistencia.APROBADO)

    def test_token_expirado(self):
        bitacora, token = self.bitacora_pendiente()
        TokenAcceso.objects.filter(bitacora=bitacora).update(fecha_expiracion=timezone.now() - timedelta(minutes=1))
        url = reverse('externo:validar_bitacora', args=[bitacora.id_bitacora, token])
        self.assertEqual(self.client.get(url).status_code, 410)


class CP08ControlAccesoPorRol(BaseSGP):
    def test_estudiante_no_entra_a_ruta_de_secretaria(self):
        self.entrar(self.estudiante)
        self.assertEqual(self.client.get('/secretaria/convenios/gestionar/').status_code, 403)
        self.assertEqual(self.client.post(reverse('convenios:nuevo_convenio'), {}).status_code, 403)

    def test_sin_sesion_redirige_al_login(self):
        respuesta = self.client.get('/secretaria/convenios/gestionar/')
        self.assertEqual(respuesta.status_code, 302)
        self.assertIn(reverse('usuarios_rbac:login'), respuesta['Location'])

    def test_estudiante_no_ve_expediente_ajeno(self):
        self.entrar(self.estudiante)
        url = reverse('practicas:expediente', args=[self.expediente.id_practica])
        self.assertEqual(self.client.get(url).status_code, 403)


class CP09Evaluaciones(BaseSGP):
    def test_registra_evaluacion_laboral_y_academica(self):
        ExpedientePractica.objects.filter(pk=self.expediente.pk).update(estado_practica=ExpedientePractica.EN_CIERRE)
        _, token = token_service.generar_token(self.expediente, self.supervisor, TokenAcceso.TIPO_EVALUACION_LABORAL)
        url = reverse('externo:evaluacion_laboral', args=[self.expediente.id_practica, token])
        self.assertContains(self.client.post(url, {'calificacion': '6.5', 'observaciones': 'Buen desempeño'}),
                            'fue registrada')
        self.entrar(self.docente)
        self.client.post(reverse('evaluaciones:academica', args=[self.expediente.id_practica]),
                         {'calificacion': '6.0', 'observaciones': 'Cumple'})
        evaluaciones = EvaluacionDesempeno.objects.filter(practica=self.expediente,
                                                          estado_evaluacion=EvaluacionDesempeno.COMPLETADA)
        self.assertEqual(evaluaciones.count(), 2)
        laboral = evaluaciones.get(tipo_evaluacion=EvaluacionDesempeno.LABORAL)
        self.assertEqual(laboral.evaluador_empresarial, self.supervisor)
        self.assertIsNone(laboral.evaluador_usuario)


class CP10VisacionYCierre(BaseSGP):
    def test_bloquea_visacion_con_requisitos_pendientes_y_luego_aprueba(self):
        self.entrar(self.jefe)
        url = reverse('evaluaciones:visar', args=[self.expediente.id_practica])
        self.client.post(url, {'decision': 'aprobar'})
        self.expediente.refresh_from_db()
        self.assertEqual(self.expediente.estado_practica, ExpedientePractica.EN_CURSO)

        # Se completan los requisitos: horas, bitácoras aprobadas y ambas evaluaciones
        for dias in (1, 2):
            BitacoraAsistencia.objects.create(practica=self.expediente, fecha=self.hoy - timedelta(days=dias),
                                              horas_registradas=Decimal('8'), actividades_detalle='ok',
                                              estado_validacion=BitacoraAsistencia.APROBADO)
        ExpedientePractica.objects.filter(pk=self.expediente.pk).update(
            horas_acumuladas_aprobadas=Decimal('16'), estado_practica=ExpedientePractica.EN_CIERRE)
        EvaluacionDesempeno.objects.create(practica=self.expediente, tipo_evaluacion=EvaluacionDesempeno.LABORAL,
                                           evaluador_empresarial=self.supervisor, calificacion=Decimal('6'),
                                           estado_evaluacion=EvaluacionDesempeno.COMPLETADA)
        EvaluacionDesempeno.objects.create(practica=self.expediente, tipo_evaluacion=EvaluacionDesempeno.ACADEMICA,
                                           evaluador_usuario=self.docente, calificacion=Decimal('6'),
                                           estado_evaluacion=EvaluacionDesempeno.COMPLETADA)
        self.client.post(url, {'decision': 'aprobar'})
        self.expediente.refresh_from_db()
        self.assertEqual(self.expediente.estado_practica, ExpedientePractica.APROBADA)

    def test_solo_jefe_puede_visar(self):
        self.entrar(self.secretaria)
        url = reverse('evaluaciones:visar', args=[self.expediente.id_practica])
        self.assertEqual(self.client.post(url, {'decision': 'aprobar'}).status_code, 403)


class CP11BitacoraDuplicada(BaseSGP):
    def test_no_permite_dos_bitacoras_en_la_misma_fecha(self):
        original, _ = self.bitacora_pendiente(dias_atras=1)
        self.entrar(self.estudiante_activo)
        respuesta = self.client.post(reverse('bitacoras:nueva'), {
            'fecha': original.fecha.isoformat(), 'hora_entrada': '10:00', 'hora_salida': '12:00',
            'horas_registradas': '2', 'actividades_detalle': 'Intento de registro duplicado',
        })
        self.assertContains(respuesta, 'Ya existe una bitácora registrada para esa fecha', status_code=400)
        self.assertEqual(BitacoraAsistencia.objects.filter(practica=self.expediente, fecha=original.fecha).count(), 1)
        original.refresh_from_db()
        self.assertEqual(original.horas_registradas, Decimal('8'))


class CP12TokenAsociadoABitacora(BaseSGP):
    def test_token_no_sirve_para_otra_bitacora(self):
        bitacora_a, token_a = self.bitacora_pendiente(dias_atras=1)
        bitacora_b, _ = self.bitacora_pendiente(dias_atras=2)
        url = reverse('externo:validar_bitacora', args=[bitacora_b.id_bitacora, token_a])
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertEqual(self.client.post(url, {'decision': 'aprobar'}).status_code, 403)
        bitacora_b.refresh_from_db()
        self.assertEqual(bitacora_b.estado_validacion, BitacoraAsistencia.PENDIENTE)
        # El token original sigue sirviendo solo para su bitácora
        url_a = reverse('externo:validar_bitacora', args=[bitacora_a.id_bitacora, token_a])
        self.assertEqual(self.client.get(url_a).status_code, 200)


class ReglasAdicionales(BaseSGP):
    def test_validacion_secretaria_descuenta_cupo(self):
        expediente = ExpedientePractica.objects.create(
            estudiante=self.estudiante, convenio=self.convenio, estado_practica=ExpedientePractica.SOLICITADA,
            horas_totales_requeridas=360, fecha_inicio_practica=self.hoy,
        )
        self.entrar(self.secretaria)
        self.client.post(reverse('practicas:validar', args=[expediente.id_practica]),
                         {'docente': self.docente.id_usuario, 'supervisor': self.supervisor.id_supervisor_empresarial})
        expediente.refresh_from_db()
        self.convenio.refresh_from_db()
        self.assertEqual(expediente.estado_practica, ExpedientePractica.VALIDADA)
        self.assertEqual(self.convenio.cupos_disponibles, 1)

    def test_contrasena_guardada_con_hash_argon2(self):
        self.assertTrue(self.estudiante.password.startswith('argon2'))

    def test_login_incorrecto_muestra_mensaje_generico(self):
        respuesta = self.client.post(reverse('usuarios_rbac:login'),
                                     {'email': 'estudiante@test.example', 'password': 'incorrecta'})
        self.assertContains(respuesta, 'Correo o contraseña incorrectos.', status_code=401)

    def test_aprobar_ultima_bitacora_pasa_a_cierre(self):
        ExpedientePractica.objects.filter(pk=self.expediente.pk).update(horas_acumuladas_aprobadas=Decimal('8'))
        bitacora, token = self.bitacora_pendiente()
        self.client.post(reverse('externo:validar_bitacora', args=[bitacora.id_bitacora, token]), {'decision': 'aprobar'})
        self.expediente.refresh_from_db()
        self.assertEqual(self.expediente.estado_practica, ExpedientePractica.EN_CIERRE)
        self.assertTrue(TokenAcceso.objects.filter(practica=self.expediente,
                                                   tipo=TokenAcceso.TIPO_EVALUACION_LABORAL).exists())
