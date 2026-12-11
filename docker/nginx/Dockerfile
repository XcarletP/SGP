# Servidor inverso: termina HTTPS (TLS 1.3), entrega archivos estáticos y reenvía a Gunicorn.
FROM nginx:1.27-alpine

RUN apk add --no-cache openssl

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY generar-certificado.sh /docker-entrypoint.d/05-generar-certificado.sh

RUN sed -i 's/\r$//' /docker-entrypoint.d/05-generar-certificado.sh \
    && chmod +x /docker-entrypoint.d/05-generar-certificado.sh
