#!/bin/sh
# Si no hay certificado en /etc/nginx/certs, crea uno autofirmado (solo para pruebas).
# En un servidor real se reemplaza por un certificado válido (ver manual del servidor).
set -e
DIRECTORIO=/etc/nginx/certs
if [ ! -f "$DIRECTORIO/sgp.crt" ] || [ ! -f "$DIRECTORIO/sgp.key" ]; then
    mkdir -p "$DIRECTORIO"
    openssl req -x509 -nodes -newkey rsa:2048 -days 365 \
        -subj "/CN=${SGP_DOMINIO:-localhost}" \
        -keyout "$DIRECTORIO/sgp.key" -out "$DIRECTORIO/sgp.crt"
    echo "Certificado autofirmado generado para ${SGP_DOMINIO:-localhost}."
fi
