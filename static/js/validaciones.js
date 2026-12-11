// Validaciones inmediatas en el navegador (comodidad para el usuario).
// El servidor vuelve a validar todo: estas reglas no reemplazan la validación del backend.
(function () {
    'use strict';

    function marcarError(campo, mensaje) {
        campo.classList.add('campo-error');
        campo.setAttribute('aria-invalid', 'true');
        var grupo = campo.closest('.grupo') || campo.parentElement;
        var aviso = grupo.querySelector('.error-cliente');
        if (!aviso) {
            aviso = document.createElement('p');
            aviso.className = 'error-campo error-cliente';
            aviso.setAttribute('role', 'alert');
            grupo.appendChild(aviso);
        }
        aviso.textContent = mensaje;
    }

    function limpiarError(campo) {
        campo.classList.remove('campo-error');
        campo.removeAttribute('aria-invalid');
        var grupo = campo.closest('.grupo') || campo.parentElement;
        var aviso = grupo.querySelector('.error-cliente');
        if (aviso) { aviso.remove(); }
    }

    function validarFormulario(formulario) {
        var primero = null;
        formulario.querySelectorAll('[required]').forEach(function (campo) {
            if (campo.disabled) { return; }
            var vacio = campo.type === 'file' ? campo.files.length === 0 : !campo.value.trim();
            if (vacio) {
                marcarError(campo, 'Este campo es obligatorio.');
                primero = primero || campo;
            } else if (!campo.checkValidity()) {
                marcarError(campo, campo.validationMessage);
                primero = primero || campo;
            } else {
                limpiarError(campo);
            }
        });
        // Reglas propias de cada formulario
        var evento = new CustomEvent('sgp:validar', { detail: { marcarError: marcarError, errores: [] } });
        formulario.dispatchEvent(evento);
        evento.detail.errores.forEach(function (campo) { primero = primero || campo; });
        if (primero) { primero.focus(); }
        return primero === null;
    }

    document.querySelectorAll('form[data-validar]').forEach(function (formulario) {
        formulario.addEventListener('submit', function (evento) {
            if (!validarFormulario(formulario)) { evento.preventDefault(); }
        });
        formulario.querySelectorAll('[required]').forEach(function (campo) {
            campo.addEventListener('input', function () { limpiarError(campo); });
            campo.addEventListener('change', function () { limpiarError(campo); });
        });
    });

    window.SGP = { marcarError: marcarError, limpiarError: limpiarError };
})();
