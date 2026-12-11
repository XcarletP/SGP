// Se ejecuta solo la primera vez que se crea el volumen de MongoDB.
// Crea la colección audit_logs, sus índices y un usuario de la aplicación que
// SOLO puede insertar y leer (no puede modificar ni borrar registros de auditoría).
const nombreBase = process.env.MONGO_INITDB_DATABASE;
const usuarioApp = process.env.MONGO_APP_USER;
const claveApp = process.env.MONGO_APP_PASSWORD;

const sgp = db.getSiblingDB(nombreBase);

sgp.createCollection('audit_logs');
sgp.audit_logs.createIndex({ 'contexto_practica.id_practica': 1, timestamp: 1 }, { name: 'idx_practica_fecha' });
sgp.audit_logs.createIndex({ evento: 1, timestamp: -1 }, { name: 'idx_evento_fecha' });
sgp.audit_logs.createIndex({ timestamp: -1 }, { name: 'idx_fecha' });

sgp.createRole({
    role: 'auditoriaSoloInsercion',
    privileges: [
        { resource: { db: nombreBase, collection: 'audit_logs' }, actions: ['find', 'insert'] },
    ],
    roles: [],
});

sgp.createUser({
    user: usuarioApp,
    pwd: claveApp,
    roles: [{ role: 'auditoriaSoloInsercion', db: nombreBase }],
});
