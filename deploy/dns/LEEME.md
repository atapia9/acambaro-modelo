# Captura del DNS (C9)

`base-2026-12-20.txt` tiene los 26 registros de `acambaro.com.mx`, leídos el 20 de diciembre de 2026 del panel de
WordPress.com y de su revisión pública, que coincidieron. Formato: nombre, TTL, tipo y valor.

`bash deploy/dns/capturar.sh` guarda una captura nueva en tu carpeta personal y la compara con la base. Córrelo antes del
ensayo, antes del corte y después de cada uno.

- **Antes del corte y después de una vuelta atrás:** debe decir IGUAL.
- **Después del corte:** solo deben cambiar los dos A de la raíz (192.0.78.24 y .25) por 35.209.123.194.
- **`www` no se borra nunca:** ya existía antes del corte y el comodín `*` depende de él.
- El A de la raíz ya tiene un TTL de 300 segundos.
- Si WordPress.com sale por otra IP de su red en el futuro, la diferencia se ve aquí y no es una falla.
