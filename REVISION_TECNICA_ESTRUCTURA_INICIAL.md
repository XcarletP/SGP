# Registro de revisión técnica de la estructura inicial del SGP

**Proyecto:** Sistema de Gestión y Seguimiento de Prácticas Profesionales (SGP)  
**Equipo:** Nousark Technologies  
**Fecha de revisión:** 02 de diciembre de 2026  
**Responsable de revisión:** Scarlette Peñaloza

## 1. Objetivo

Realizar una revisión técnica de la estructura inicial del proyecto Django, verificando su organización, configuración, dependencias y preparación del entorno de desarrollo, tomando como referencia la arquitectura definida en el informe EVA2.

## 2. Revisión de la estructura del proyecto

Se revisó la estructura inicial entregada por el equipo, identificando los siguientes componentes:

- Proyecto Django y archivo `manage.py`.
- Directorio `config/` con archivos de configuración.
- Directorio `apps/` con seis aplicaciones funcionales:
  - `usuarios_rbac`
  - `convenios`
  - `practicas`
  - `bitacoras`
  - `evaluaciones`
  - `alertas_dashboard`
- Directorio `templates/`.
- Directorio `static/`.
- Archivo `requirements.txt`.
- Archivos de configuración de entorno `.env` y `.env.example`.

**Resultado:** La organización general de carpetas y aplicaciones es coherente con la arquitectura modular definida para el proyecto.

## 3. Revisión de configuración y dependencias

Se realizaron las siguientes comprobaciones:

- Revisión de `settings.py`, incluyendo aplicaciones instaladas, middleware, rutas, plantillas y configuración de bases de datos.
- Revisión de `manage.py`, `config/urls.py` y `config/wsgi.py`.
- Revisión de las dependencias declaradas en `requirements.txt`.
- Identificación de una versión de Django que no correspondía a la rama tecnológica definida en EVA2.

**Corrección realizada:** Se reemplazó la referencia a Django 6.1.3 por Django 5.2.19, manteniendo la línea tecnológica Django 5.x establecida en el informe.

## 4. Preparación del entorno local

Se configuró un entorno de desarrollo con:

Python 3.12.10 
Django 5.2.19
Entorno virtual  `.venv` 

Se instalaron las dependencias declaradas en `requirements.txt`.

**Resultado de validación:**

- Instalación de dependencias: exitosa.
- Ejecución de `python manage.py check`: sin problemas detectados.
- Resultado: `System check identified no issues (0 silenced)`.

## 5. Observaciones y pendientes

Durante la revisión se identificaron los siguientes puntos que requieren trabajo posterior:

1. **MySQL:** La configuración de conexión está declarada, pero todavía no se ha comprobado una conexión efectiva.
2. **MongoDB:** Se identificaron las variables de configuración, pero todavía no se ha comprobado una conexión efectiva.
3. **Redis y Celery:** Se encuentran declarados en la configuración y las dependencias, pero falta verificar su funcionamiento e integración.
4. **Aplicaciones Django:** Los módulos tienen su estructura inicial, pero todavía requieren implementar modelos, vistas, servicios, lógica de negocio y pruebas.
5. **Pruebas funcionales:** La validación realizada corresponde a la configuración inicial de Django. Todavía no constituye una validación funcional integral del sistema.

## 6. Conclusión

La estructura inicial entregada constituye una base técnicamente válida para continuar con el desarrollo del SGP.

La revisión permitió comprobar la correcta carga de la configuración Django, instalar las dependencias y preparar un entorno local compatible con las tecnologías definidas en EVA2.

Se considera aprobada la estructura como punto de partida del desarrollo, quedando pendientes la configuración efectiva de los servicios de datos, la implementación de los módulos y las pruebas correspondientes.
