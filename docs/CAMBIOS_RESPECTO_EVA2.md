# Cambios y pendientes declarados respecto del diseño EVA 2

La EVA 3 exige que todo cambio respecto del diseño aprobado se declare y justifique, y que lo prometido y no
implementado se declare como pendiente. Este documento lo registra.

## 1. Cambios en el modelo de datos

| Tabla | Cambio | Motivo |
|---|---|---|
| `expedientes_practica` | `id_docente` e `id_supervisor_empresarial` admiten NULL mientras el expediente está "Solicitada". | El flujo 1 y HU03 indican que Secretaría asigna los tutores al validar la solicitud; antes de eso no existen. |
| `expedientes_practica` | Se agrega `fecha_inicio_practica` (DATE). | El flujo 1 y la pantalla UI-02 piden "fecha de inicio", pero la tabla 6 no tenía la columna. |
| `expedientes_practica` | Se agrega `observacion` (TEXT). | Guardar el motivo de rechazo de Secretaría y la observación de la visación final (UI-06 pide observación al rechazar). |
| `expedientes_practica` | Se agrega el estado `Rechazada`. | La matriz 9.2 da a Secretaría la acción "Aprobar/Rechazar" sobre la solicitud, pero la lista de estados no tenía uno para la solicitud rechazada. |
| `tokens_acceso` | La FK `id_bitacora` apunta a `bitacoras_asistencia` (puede ser NULL) y se agrega `id_practica`. | En la tabla 10, la columna `id_bitacora` apuntaba a `expedientes_practica`. El escenario 4.6 y el CP-12 asocian el token a una bitácora; el token de evaluación laboral (HU07) se asocia al expediente. |
| `tokens_acceso` | Se agrega `tipo` (`ValidacionBitacora` / `EvaluacionLaboral`). | Distinguir el token de validación de bitácora del token de evaluación laboral (ambos están en el alcance: RF06 y RF08). |
| `usuarios` | Django agrega las columnas técnicas `last_login`, `is_superuser`, `is_staff` y tablas de grupos/permisos. | Las exige el sistema de autenticación de Django. No se usan como roles de negocio: los roles siguen en la tabla `roles`. |
| `bitacoras_asistencia` | Restricción única (`id_practica`, `fecha`). | CP-11: una bitácora por expediente y fecha. |
| `evaluaciones_desempeno` | Restricción CHECK de evaluador según tipo y única (`id_practica`, `tipo_evaluacion`). | Nota de la tabla 9 del informe (un evaluador según el tipo). |

## 2. Cambios de comportamiento o infraestructura

| Tema | Diseño EVA 2 | Implementación | Motivo |
|---|---|---|---|
| Correos | SMTP institucional / SendGrid | El correo se escribe en los logs (`docker compose logs worker web`). | Decisión del equipo para el ambiente de evaluación: no hay servidor de correo disponible. Se cambia con la variable `DJANGO_EMAIL_BACKEND`. |
| Certificado HTTPS | Let's Encrypt / Wildcard institucional | Certificado autofirmado generado al iniciar Nginx. | Ambiente local con Docker. En un servidor real se reemplaza (ver manual del servidor). |
| Paso a "En curso" | No especificado | El expediente pasa de "Validada" a "En curso" al registrar la primera bitácora. | El informe define los estados, no el evento que los cambia. |
| Paso a "En cierre" | No especificado | Pasa a "En cierre" automáticamente al aprobarse horas que completan el 100% requerido; en ese momento se envía al supervisor el enlace de evaluación laboral. | Igual que el anterior. |
| Catálogo en la solicitud | "Catálogo de convenios vigentes" | El catálogo muestra todas las empresas con su estado (con cupos, sin cupos, convenio no vigente); el servidor bloquea las no habilitadas con el mensaje de RN01. | Permite ejecutar CP-02 tal como está escrito ("intentar seleccionar una empresa con convenio vencido o sin cupos"). |
| Bitácora observada | No especificado | El estudiante puede corregir una bitácora "Observada"; vuelve a "Pendiente" con un enlace nuevo. Las bitácoras "Pendiente" y "Aprobado" no se pueden modificar. | UI-03 menciona "bitácoras pendientes de corrección". |

## 3. Valores que el informe no define (deben confirmarse)

| Valor | Valor usado | Dónde se cambia |
|---|---|---|
| Tope diario de horas (RN02) | Sin tope adicional (solo se valida que no superen el tiempo entre entrada y salida y que no excedan 24 h) | Variable `SGP_TOPE_HORAS_DIARIAS` |
| Escala de calificación | 1.0 a 7.0 | Variables `SGP_NOTA_MINIMA` y `SGP_NOTA_MAXIMA` |
| Tamaño máximo de archivo | 5 MB (PDF, JPG o PNG) | Variable `SGP_MAX_UPLOAD_MB` |
| Duración de la sesión | 30 minutos de inactividad | Variable `DJANGO_SESION_SEGUNDOS` |

## 4. Pendientes (fuera del MVP según la sección 2.2 del informe)

| Backlog | Funcionalidad | Estado | Impacto |
|---|---|---|---|
| BL-09 (HU09, RF10) | Dashboard administrativo (UI-07) y alertas tempranas por inactividad (3, 5 y 8 días, RN03/RN04) | Pendiente (Incremento 2) | El CP-10 menciona el dashboard en su paso 1: esa parte no se puede ejecutar. El bloqueo de la visación (resto del CP-10) sí está implementado. |
| BL-10 (HU12, HU13, RF12) | Subrogancias y prórrogas | Pendiente (Incremento 2) | El informe indicaba cubrirlas con edición controlada de Secretaría con registro en auditoría. En esta versión solo se pueden corregir desde el panel técnico `/admin/` (cuenta de superusuario) y esas ediciones **no** quedan en `audit_logs`. |
| BL-11 (RNF05 avanzado) | Modo de alto contraste dinámico | Pendiente (Incremento 2) | Se aplican los criterios base de accesibilidad (etiquetas, contraste, foco visible, navegación por teclado). |
