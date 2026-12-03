function togglePassword() {

    const passwordInput = document.getElementById("password");

    if (passwordInput.type === "password") {
        passwordInput.type = "text";
    } else {
        passwordInput.type = "password";
    }

}

function showLoginError() {

    const errorMessage = document.querySelector(".login-error");

    errorMessage.style.display = "block";

}