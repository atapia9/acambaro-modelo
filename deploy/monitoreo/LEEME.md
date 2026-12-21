# Monitoreo externo del sitio (C8)

Preparado el 20 de diciembre de 2026 con asistencia de Claude (Anthropic). **Estado: instalado el 20 de
diciembre de 2026; falta confirmar que el correo de prueba llegó a las dos direcciones.**

Google Cloud abre la portada y `/api/salud` cada 5 minutos desde tres regiones de Estados Unidos. Si fallan desde dos o más
durante 5 minutos, manda un correo a dos direcciones. Conviene que una esté fuera de `@acambaro.com.mx`.

| Cuándo | Comando, en la Mac o en Cloud Shell, dentro de `deploy/monitoreo` |
| :--- | :--- |
| Instalar | `bash monitoreo.sh instalar correo1 correo2` |
| Probar que llega el correo | `bash monitoreo.sh prueba` y, al recibirlo, `bash monitoreo.sh quitar-prueba` |
| Después del corte | `bash monitoreo.sh corte` (suma `acambaro.com.mx`, su `/api/salud` y `www`) |
| Ver lo instalado | `bash monitoreo.sh ver` |

- C8 se cierra cuando el correo de prueba llega a las dos direcciones; revisa también spam.
- Las visitas del monitoreo no inflan `scripts/estadisticas-visitas.sh`: ese resumen ya descarta los robots por su nombre.
- Costo: las verificaciones tienen un millón de ejecuciones gratis al mes y estas usan unas 52,000 (130,000 después del corte).
  El precio de las alertas y su fecha de inicio están por verificar en la página de precios de Google Cloud.
- No vigila el respaldo diario (C7) ni que los correos de los formularios salgan.

Prueba sin tocar Google Cloud: `bash deploy/monitoreo/pruebas/probar.sh`.
