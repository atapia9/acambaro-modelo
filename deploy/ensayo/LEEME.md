# Ensayo del corte con vuelta atrás (C11)

Preparado el 20 de diciembre de 2026 con asistencia de Claude (Anthropic). Fecha: miércoles 23 de diciembre, por la tarde.
Practica con `ensayo.acambaro.com.mx`; no toca la raíz, `www`, `sdda` ni `piloto`. Calcula unos 30 minutos con las revisiones.

**Antes de empezar:** ten abierto WordPress.com → Dominios → `acambaro.com.mx` → Registros DNS. No abras
`ensayo.acambaro.com.mx` en el navegador antes de tiempo: el comodín podría quedar guardado varias horas en tu red.

| Paso | Comando, en la terminal de la Mac | Qué haces tú |
| :--- | :--- | :--- |
| 1 | `bash deploy/ensayo/ensayo.sh antes` | Nada. Debe terminar en «LISTO PARA EL ENSAYO» |
| 2 | `bash deploy/ensayo/ensayo.sh ida` | Escribir ENSAYO y, cuando lo pida, agregar el A `ensayo` → 35.209.123.194, TTL 300 |
| 3 | `bash deploy/ensayo/ensayo.sh vuelta` | Cuando lo pida, borrar ese mismo registro y ningún otro |

- **Se aprueba** si todo el ensayo, ida y vuelta, tarda 15 minutos o menos y el DNS queda igual a la base.
- **Alto:** si algo falla o pasan 15 minutos, corre `vuelta`. Funciona aunque `ida` se haya quedado a la mitad.
- El registro con las horas queda en `~/ensayo-acambaro/registro.txt`.

**Lo que no prueba**, y conviene mirar ese día sin cambiar nada: dónde se cambia el dominio principal en WordPress.com, y si al
borrar un A propio de la raíz WordPress.com repone los suyos (preguntar a su soporte antes del 29).

Prueba sin tocar nada real: `bash deploy/ensayo/pruebas/probar.sh`.
