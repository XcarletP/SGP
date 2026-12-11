#!/bin/bash
# Se ejecuta solo la primera vez que se crea el volumen de MySQL.
# Permite al usuario de la aplicación crear la base temporal que usan las pruebas automáticas.
mysql -uroot -p"${MYSQL_ROOT_PASSWORD}" <<SQL
GRANT ALL PRIVILEGES ON \`test_${MYSQL_DATABASE}\`.* TO '${MYSQL_USER}'@'%';
FLUSH PRIVILEGES;
SQL
