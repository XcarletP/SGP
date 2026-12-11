"""Registro y consulta de auditoría en MongoDB, colección audit_logs (sección 8 del informe EVA 2).

- Solo inserción: la aplicación usa un usuario de MongoDB que únicamente puede insertar y leer.
- Nunca se guarda el valor de un token ni contraseñas.
- Si MongoDB no responde, el flujo principal (MySQL) no se detiene: el error queda en el log.
"""
import logging

from django.conf import settings
from django.utils import timezone
from pymongo import ASCENDING, MongoClient
from pymongo.errors import PyMongoError

logger = logging.getLogger(__name__)

_cliente = None


def _coleccion():
    global _cliente
    if _cliente is None:
        _cliente = MongoClient(settings.MONGO_URI, serverSelectionTimeoutMS=3000, tz_aware=True)
    return _cliente[settings.MONGO_DB_NAME]['audit_logs']


def ip_origen(request):
    if request is None:
        return None
    if settings.SGP_USAR_IP_PROXY and request.META.get('HTTP_X_REAL_IP'):
        return request.META['HTTP_X_REAL_IP']  # la escribe Nginx con la IP real del cliente
    return request.META.get('REMOTE_ADDR')


def actor_usuario(usuario, request=None):
    actor = {'ip_origen': ip_origen(request)}
    if usuario is not None and usuario.is_authenticated:
        actor.update({'tipo': usuario.rol.nombre_rol, 'id_usuario': usuario.id_usuario})
    else:
        actor.update({'tipo': 'Anonimo'})
    return actor


def actor_supervisor(supervisor, request=None):
    return {
        'tipo': 'SupervisorEmpresarial',
        'id_supervisor_empresarial': supervisor.id_supervisor_empresarial,
        'ip_origen': ip_origen(request),
    }


def contexto_practica(practica=None, bitacora=None):
    if bitacora is not None and practica is None:
        practica = bitacora.practica
    if practica is None:
        return None
    return {
        'id_practica': practica.id_practica,
        'id_estudiante': practica.estudiante_id,
        'id_bitacora': bitacora.id_bitacora if bitacora is not None else None,
    }


def registrar_evento(evento, *, actor, practica=None, bitacora=None, detalle=None, resultado='EXITOSO',
                     mecanismo='SESION_INSTITUCIONAL'):
    """Inserta un documento en audit_logs con la estructura definida en el informe (8.2)."""
    if not settings.SGP_AUDITORIA_HABILITADA:
        return
    documento = {
        'timestamp': timezone.now(),
        'evento': evento,
        'actor': actor,
        'contexto_practica': contexto_practica(practica, bitacora),
        'detalle_cambio': detalle or {},
        'metadatos_sistema': {'resultado': resultado, 'mecanismo_acceso': mecanismo},
    }
    try:
        _coleccion().insert_one(documento)
    except PyMongoError:
        logger.exception('No se pudo registrar el evento de auditoría %s en MongoDB.', evento)


def eventos_por_practica(id_practica, limite=200):
    """Consulta definida en 8.3: reconstruye cronológicamente lo ocurrido en un expediente."""
    if not settings.SGP_AUDITORIA_HABILITADA:
        return [], False
    try:
        cursor = (
            _coleccion()
            .find({'contexto_practica.id_practica': id_practica}, {'_id': 0})
            .sort('timestamp', ASCENDING)
            .limit(limite)
        )
        return list(cursor), True
    except PyMongoError:
        logger.exception('No se pudo consultar la auditoría del expediente %s.', id_practica)
        return [], False


def eventos_recientes(evento=None, desde=None, hasta=None, limite=200):
    """Consulta por tipo de evento y rango de fechas (también descrita en 8.3)."""
    if not settings.SGP_AUDITORIA_HABILITADA:
        return [], False
    filtro = {}
    if evento:
        filtro['evento'] = evento
    if desde or hasta:
        filtro['timestamp'] = {}
        if desde:
            filtro['timestamp']['$gte'] = desde
        if hasta:
            filtro['timestamp']['$lte'] = hasta
    try:
        cursor = _coleccion().find(filtro, {'_id': 0}).sort('timestamp', -1).limit(limite)
        return list(cursor), True
    except PyMongoError:
        logger.exception('No se pudo consultar la auditoría.')
        return [], False
