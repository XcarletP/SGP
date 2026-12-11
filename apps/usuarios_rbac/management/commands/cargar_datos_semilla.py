"""Carga datos semilla ficticios para ejecutar los casos de prueba CP-01 a CP-12.

Uso:
    python manage.py cargar_datos_semilla            # carga inicial (si ya existen, no duplica)
    python manage.py cargar_datos_semilla --solo-enlaces   # vuelve a emitir los enlaces de prueba

Las contraseñas NO están en el código: se leen de variables de entorno
(SGP_SEED_PASSWORD_SECRETARIA, _DOCENTE, _JEFE y _ESTUDIANTE).
Los enlaces con token se muestran una sola vez en pantalla (en la base solo queda su hash).
"""
import os
from datetime import timedelta
from decimal import Decimal

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.bitacoras.models import BitacoraAsistencia
from apps.convenios.models import Convenio, Empresa, SupervisorEmpresarial
from apps.practicas.models import Documento, ExpedientePractica
from apps.usuarios_rbac import services as token_service
from apps.usuarios_rbac.models import Rol, TokenAcceso, Usuario

DOMINIO = 'itp.example'  # dominio ficticio reservado: ningún correo llega a una casilla real


def rut_con_dv(numero):
    suma, factor = 0, 2
    for digito in reversed(str(numero)):
        suma += int(digito) * factor
        factor = 2 if factor == 7 else factor + 1
    resto = 11 - (suma % 11)
    return f'{numero}-' + {11: '0', 10: 'K'}.get(resto, str(resto))


def dias_habiles_hacia_atras(cantidad, desde):
    """Devuelve 'cantidad' fechas hábiles (lunes a viernes) anteriores a 'desde', de la más antigua a la más nueva."""
    fechas, dia = [], desde
    while len(fechas) < cantidad:
        dia -= timedelta(days=1)
        if dia.weekday() < 5:
            fechas.append(dia)
    return list(reversed(fechas))


CARTA_PDF = b'%PDF-1.4\n% Carta de aceptacion ficticia - datos semilla SGP\n%%EOF\n'


class Command(BaseCommand):
    help = 'Carga datos semilla ficticios (usuarios por rol, empresas, convenios y prácticas de prueba).'

    def add_arguments(self, parser):
        parser.add_argument('--solo-enlaces', action='store_true',
                            help='No crea datos: solo emite nuevos enlaces de prueba para el Supervisor Empresarial.')

    def handle(self, *args, **opciones):
        if opciones['solo_enlaces']:
            self._emitir_enlaces()
            return
        if Usuario.objects.filter(correo=f'estudiante1@{DOMINIO}').exists():
            self.stdout.write(self.style.WARNING(
                'Los datos semilla ya estaban cargados. Para obtener enlaces nuevos use --solo-enlaces.'))
            return
        contrasenas = self._leer_contrasenas()
        with transaction.atomic():
            self._cargar(contrasenas)
        self.stdout.write(self.style.SUCCESS('Datos semilla cargados correctamente.'))
        self._emitir_enlaces()

    def _leer_contrasenas(self):
        contrasenas = {}
        for clave in ('SECRETARIA', 'DOCENTE', 'JEFE', 'ESTUDIANTE'):
            valor = os.getenv(f'SGP_SEED_PASSWORD_{clave}', '')
            if len(valor) < 12:
                raise CommandError(f'Defina SGP_SEED_PASSWORD_{clave} (mínimo 12 caracteres) en el archivo .env.')
            contrasenas[clave] = valor
        return contrasenas

    def _usuario(self, rol, numero_rut, nombre, correo, contrasena):
        return Usuario.objects.create_user(
            correo=correo, password=contrasena, rol=rol, rut=rut_con_dv(numero_rut), nombre_completo=nombre,
        )

    def _cargar(self, pw):
        hoy = timezone.localdate()
        roles = {
            nombre: Rol.objects.get_or_create(nombre_rol=nombre, defaults={'descripcion': descripcion})[0]
            for nombre, descripcion in [
                (Rol.ESTUDIANTE, 'Solicita su práctica y registra bitácoras diarias.'),
                (Rol.SECRETARIA, 'Gestiona empresas y convenios y valida solicitudes.'),
                (Rol.DOCENTE, 'Seguimiento formativo y evaluación académica.'),
                (Rol.JEFE_CARRERA, 'Visación y aprobación final de prácticas.'),
            ]
        }

        # Usuarios institucionales (nombres ficticios)
        self._usuario(roles[Rol.SECRETARIA], 15876432, 'Carolina Muñoz Vega', f'secretaria@{DOMINIO}', pw['SECRETARIA'])
        docente1 = self._usuario(roles[Rol.DOCENTE], 13456789, 'Rodrigo Salinas Pérez', f'docente1@{DOMINIO}', pw['DOCENTE'])
        docente2 = self._usuario(roles[Rol.DOCENTE], 14567890, 'Daniela Fuentes Ríos', f'docente2@{DOMINIO}', pw['DOCENTE'])
        self._usuario(roles[Rol.JEFE_CARRERA], 12345678, 'Patricio Morales Soto', f'jefe@{DOMINIO}', pw['JEFE'])
        est1 = self._usuario(roles[Rol.ESTUDIANTE], 21111111, 'Camila Torres Araya', f'estudiante1@{DOMINIO}', pw['ESTUDIANTE'])
        est2 = self._usuario(roles[Rol.ESTUDIANTE], 21222333, 'Juan Morales Díaz', f'estudiante2@{DOMINIO}', pw['ESTUDIANTE'])
        est3 = self._usuario(roles[Rol.ESTUDIANTE], 21333444, 'Josefina Varela Castro', f'estudiante3@{DOMINIO}', pw['ESTUDIANTE'])
        est4 = self._usuario(roles[Rol.ESTUDIANTE], 21444555, 'Matías Herrera Lagos', f'estudiante4@{DOMINIO}', pw['ESTUDIANTE'])
        del est1  # sin práctica: se usa en CP-01, CP-02 y CP-08

        # Empresas y convenios (ficticios)
        nousark = Empresa.objects.create(razon_social='Nousark Technologies SpA', rut_empresa=rut_con_dv(76111222),
                                         direccion='Av. Providencia 1234, Santiago', correo_contacto=f'contacto@nousark.example',
                                         telefono_contacto='+56222223333')
        andes = Empresa.objects.create(razon_social='Constructora Andes Sur Ltda.', rut_empresa=rut_con_dv(76222333),
                                       direccion='Los Carrera 455, Concepción', correo_contacto=f'contacto@andessur.example')
        logistica = Empresa.objects.create(razon_social='Logística Pacífico SpA', rut_empresa=rut_con_dv(76333444),
                                           direccion='Av. Brasil 2020, Valparaíso', correo_contacto=f'contacto@logpacifico.example')
        austral = Empresa.objects.create(razon_social='Servicios Digitales Austral SpA', rut_empresa=rut_con_dv(76444555),
                                         direccion='Errázuriz 870, Puerto Montt', correo_contacto=f'contacto@digaustral.example')

        conv_nousark = Convenio.objects.create(empresa=nousark, fecha_inicio=hoy - timedelta(days=365),
                                               fecha_termino=hoy + timedelta(days=365), estado_convenio=Convenio.VIGENTE,
                                               cupos_disponibles=5)
        # CP-02: convenio vencido
        Convenio.objects.create(empresa=andes, fecha_inicio=hoy - timedelta(days=730), fecha_termino=hoy - timedelta(days=30),
                                estado_convenio=Convenio.VENCIDO, cupos_disponibles=3)
        # CP-02: convenio vigente pero sin cupos
        Convenio.objects.create(empresa=logistica, fecha_inicio=hoy - timedelta(days=180), fecha_termino=hoy + timedelta(days=180),
                                estado_convenio=Convenio.VIGENTE, cupos_disponibles=0)
        conv_austral = Convenio.objects.create(empresa=austral, fecha_inicio=hoy - timedelta(days=400),
                                               fecha_termino=hoy + timedelta(days=300), estado_convenio=Convenio.VIGENTE,
                                               cupos_disponibles=3)

        sup_nousark = SupervisorEmpresarial.objects.create(empresa=nousark, nombre_completo='Andrea Paredes Lillo',
                                                           correo=f'apardes@nousark.example', telefono='+56911112222')
        SupervisorEmpresarial.objects.create(empresa=andes, nombre_completo='Luis Contreras Mena',
                                             correo=f'lcontreras@andessur.example')
        SupervisorEmpresarial.objects.create(empresa=logistica, nombre_completo='Sofía Reyes Bravo',
                                             correo=f'sreyes@logpacifico.example')
        sup_austral = SupervisorEmpresarial.objects.create(empresa=austral, nombre_completo='Felipe Navarro Soto',
                                                           correo=f'fnavarro@digaustral.example', telefono='+56933334444')

        # Estudiante 2: práctica en curso (CP-03, CP-04, CP-05, CP-06, CP-07, CP-11, CP-12)
        fechas2 = dias_habiles_hacia_atras(5, hoy)
        exp2 = self._expediente(est2, conv_nousark, docente1, sup_nousark, ExpedientePractica.EN_CURSO, 360,
                                fechas2[0] - timedelta(days=7))
        for fecha in fechas2[:3]:
            self._bitacora(exp2, fecha, BitacoraAsistencia.APROBADO)
        self._bitacora(exp2, fechas2[3], BitacoraAsistencia.PENDIENTE)  # enlace A
        self._bitacora(exp2, fechas2[4], BitacoraAsistencia.PENDIENTE)  # enlace B
        exp2.horas_acumuladas_aprobadas = Decimal('24')
        exp2.save(update_fields=['horas_acumuladas_aprobadas'])

        # Estudiante 3: 100% de horas aprobadas, en cierre, evaluaciones pendientes (CP-09 y CP-10)
        fechas3 = dias_habiles_hacia_atras(45, hoy)
        exp3 = self._expediente(est3, conv_austral, docente1, sup_austral, ExpedientePractica.EN_CIERRE, 360,
                                fechas3[0], fecha_termino=hoy + timedelta(days=10))
        for fecha in fechas3:
            self._bitacora(exp3, fecha, BitacoraAsistencia.APROBADO)
        exp3.horas_acumuladas_aprobadas = Decimal('360')
        exp3.save(update_fields=['horas_acumuladas_aprobadas'])

        # Estudiante 4: horas incompletas (CP-10: la visación debe quedar bloqueada)
        fechas4 = dias_habiles_hacia_atras(10, hoy)
        exp4 = self._expediente(est4, conv_austral, docente2, sup_austral, ExpedientePractica.EN_CURSO, 360, fechas4[0])
        for fecha in fechas4:
            self._bitacora(exp4, fecha, BitacoraAsistencia.APROBADO)
        exp4.horas_acumuladas_aprobadas = Decimal('80')
        exp4.save(update_fields=['horas_acumuladas_aprobadas'])

        # Cupos ya ocupados por las prácticas validadas
        Convenio.objects.filter(pk=conv_nousark.pk).update(cupos_disponibles=4)
        Convenio.objects.filter(pk=conv_austral.pk).update(cupos_disponibles=1)

    def _expediente(self, estudiante, convenio, docente, supervisor, estado, horas, inicio, fecha_termino=None):
        expediente = ExpedientePractica.objects.create(
            estudiante=estudiante, convenio=convenio, docente=docente, supervisor_empresarial=supervisor,
            estado_practica=estado, horas_totales_requeridas=horas, fecha_inicio_practica=inicio,
            fecha_termino_practica=fecha_termino or inicio + timedelta(days=120),
        )
        documento = Documento(practica=expediente, tipo_documento=Documento.TIPO_CARTA,
                              nombre_archivo='carta_aceptacion.pdf', estado_revision=Documento.APROBADO)
        documento.ruta_archivo.save('carta_aceptacion.pdf', ContentFile(CARTA_PDF), save=False)
        documento.save()
        return expediente

    def _bitacora(self, expediente, fecha, estado):
        from datetime import time
        return BitacoraAsistencia.objects.create(
            practica=expediente, fecha=fecha, hora_entrada=time(9, 0), hora_salida=time(18, 0),
            horas_registradas=Decimal('8'), estado_validacion=estado,
            actividades_detalle='Actividades de apoyo en el área de desarrollo de software (dato ficticio).',
            fecha_validacion=timezone.now() if estado == BitacoraAsistencia.APROBADO else None,
        )

    def _emitir_enlaces(self):
        """Emite enlaces nuevos para las bitácoras pendientes y evaluaciones laborales de los datos semilla."""
        self.stdout.write('\nEnlaces de prueba para el Supervisor Empresarial (cópielos ahora: no se vuelven a mostrar):')
        pendientes = BitacoraAsistencia.objects.filter(
            estado_validacion=BitacoraAsistencia.PENDIENTE, practica__estudiante__correo__endswith=f'@{DOMINIO}',
            practica__estado_practica=ExpedientePractica.EN_CURSO,
        ).select_related('practica__supervisor_empresarial', 'practica__estudiante').order_by('fecha')
        for bitacora in pendientes:
            _, token = token_service.generar_token(
                bitacora.practica, bitacora.practica.supervisor_empresarial, TokenAcceso.TIPO_VALIDACION_BITACORA,
                bitacora=bitacora,
            )
            self.stdout.write(f'  Bitácora {bitacora.id_bitacora} ({bitacora.practica.estudiante.nombre_completo}, '
                              f'{bitacora.fecha:%d/%m/%Y}): {token_service.enlace_bitacora(bitacora.id_bitacora, token)}')
        en_cierre = ExpedientePractica.objects.filter(
            estado_practica=ExpedientePractica.EN_CIERRE, estudiante__correo__endswith=f'@{DOMINIO}',
        ).exclude(evaluaciones__tipo_evaluacion='Laboral', evaluaciones__estado_evaluacion='Completada')
        for expediente in en_cierre.select_related('supervisor_empresarial', 'estudiante'):
            _, token = token_service.generar_token(
                expediente, expediente.supervisor_empresarial, TokenAcceso.TIPO_EVALUACION_LABORAL
            )
            self.stdout.write(f'  Evaluación laboral expediente {expediente.id_practica} '
                              f'({expediente.estudiante.nombre_completo}): '
                              f'{token_service.enlace_evaluacion(expediente.id_practica, token)}')
