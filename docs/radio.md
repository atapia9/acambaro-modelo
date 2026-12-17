# /radio/: el podcast en el sitio

- Datos en `data/radio.json`; página generada con `python3 scripts/radio-generar.py` (requiere `ffprobe`).
- Audio en `radio/audio/`, servido desde la misma VM: la CSP no permite reproductores incrustados de Spotify ni de YouTube.
- Las escuchas en esta página **no** aparecen en las estadísticas de Spotify o Apple. Se miden con el evento
  `radio_reproduccion` (destino = `ep01`, `ep02`…). Los clics a plataformas se miden con `radio_plataforma`.
- Cada episodio lleva el aviso de que las voces son de inteligencia artificial, en el audio y en el texto.

## Episodio nuevo

1. Copiar el MP3 a `radio/audio/` (minúsculas, sin acentos ni espacios).
2. Agregarlo a `episodios` en `data/radio.json`.
3. Correr el script, revisar en local y abrir el PR.

## Plataformas

Cuando cada plataforma apruebe el programa, pegar su enlace en `plataformas` y volver a correr el script.
Las que tienen `url` vacía no se muestran.
