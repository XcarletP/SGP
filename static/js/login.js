function togglePassword() {

    const passwordInput = document.getElementById("password");
    const boton = document.querySelector(".toggle-password");

    if (passwordInput.type === "password") {
        passwordInput.type = "text";
        boton.setAttribute("aria-label", "Ocultar contraseña");
    } else {
        passwordInput.type = "password";
        boton.setAttribute("aria-label", "Mostrar contraseña");
    }

}

function showLoginError(mensaje) {

    const errorMessage = document.querySelector(".login-error");

    if (mensaje) {
        errorMessage.textContent = mensaje;
    }
    errorMessage.style.display = "block";

}

// Validación inmediata: campos obligatorios antes de enviar (el servidor valida igual)
document.addEventListener("DOMContentLoaded", function () {
    const formulario = document.querySelector(".login-content form");
    const boton = document.querySelector(".toggle-password");

    if (boton) {
        boton.addEventListener("click", togglePassword);
    }

    if (formulario) {
        formulario.addEventListener("submit", function (evento) {
            const correo = document.getElementById("email");
            const contrasena = document.getElementById("password");
            if (!correo.value.trim() || !contrasena.value) {
                evento.preventDefault();
                showLoginError("Ingrese su correo electrónico y su contraseña.");
            }
        });
    }
});
