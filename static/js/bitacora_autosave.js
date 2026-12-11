// Autoguardado del borrador de la bitácora en LocalStorage cada 30 segundos (RNF03, CP-04).
// El borrador vive solo en este navegador: recuperarlo NO crea una bitácora nueva;
// la bitácora se crea únicamente cuando el estudiante presiona "Enviar a validación".
(function () {
    'use strict';
    var formulario = document.getElementById('form-bitacora');
    if (!formulario) { return; }
    var clave = formulario.dataset.claveBorrador;
    var campos = ['fecha', 'hora_entrada', 'hora_salida', 'horas_registradas', 'actividades_detalle'];
    var INTERVALO_MS = 30000;

    function campo(nombre) { return formulario.elements[nombre]; }

    function guardar() {
        var datos = { guardado: new Date().toISOString() };
        var conContenido = false;
        campos.forEach(function (nombre) {
            if (campo(nombre)) {
                datos[nombre] = campo(nombre).value;
                if (campo(nombre).value) { conContenido = true; }
            }
        });
        if (!conContenido) { return; }
        try {
            localStorage.setItem(clave, JSON.stringify(datos));
            var estado = document.getElementById('estado-borrador');
            if (estado) {
                estado.textContent = 'Borrador guardado en este navegador a las ' + new Date().toLocaleTimeString('es-CL') + '.';
            }
        } catch (e) { /* almacenamiento lleno o bloqueado: no se interrumpe el registro */ }
    }

    function leer() {
        try { return JSON.parse(localStorage.getItem(clave) || 'null'); } catch (e) { return null; }
    }

    function recuperar() {
        var datos = leer();
        if (!datos) { return; }
        campos.forEach(function (nombre) {
            if (campo(nombre) && datos[nombre] !== undefined) { campo(nombre).value = datos[nombre]; }
        });
        document.getElementById('aviso-borrador').hidden = true;
        campo('actividades_detalle').focus();
    }

    function descartar() {
        localStorage.removeItem(clave);
        document.getElementById('aviso-borrador').hidden = true;
    }

    if (clave) {
        var existente = leer();
        // Si la página no trae errores del servidor, se ofrece recuperar el borrador
        if (existente && !formulario.dataset.conErrores) {
            var aviso = document.getElementById('aviso-borrador');
            aviso.querySelector('[data-fecha]').textContent = new Date(existente.guardado).toLocaleString('es-CL');
            aviso.hidden = false;
            document.getElementById('recuperar-borrador').addEventListener('click', recuperar);
            document.getElementById('descartar-borrador').addEventListener('click', descartar);
        }
        setInterval(guardar, INTERVALO_MS);
        // El borrador se elimina después de que el servidor confirma el registro (ver mis_bitacoras.html)
        formulario.addEventListener('submit', guardar);
    }

    // Validaciones propias: salida posterior a entrada y horas dentro del rango del día
    formulario.addEventListener('sgp:validar', function (evento) {
        var entrada = campo('hora_entrada').value;
        var salida = campo('hora_salida').value;
        var horas = parseFloat(campo('horas_registradas').value);
        if (entrada && salida) {
            var minutos = (parseInt(salida.slice(0, 2), 10) * 60 + parseInt(salida.slice(3, 5), 10)) -
                          (parseInt(entrada.slice(0, 2), 10) * 60 + parseInt(entrada.slice(3, 5), 10));
            if (minutos <= 0) {
                evento.detail.marcarError(campo('hora_salida'), 'La hora de salida debe ser posterior a la de entrada.');
                evento.detail.errores.push(campo('hora_salida'));
            } else if (!isNaN(horas) && horas > minutos / 60) {
                evento.detail.marcarError(campo('horas_registradas'), 'Las horas no pueden superar el tiempo entre entrada y salida.');
                evento.detail.errores.push(campo('horas_registradas'));
            }
        }
    });
})();
