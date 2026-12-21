# Respaldo diario fuera de la VM (C7)

Preparado el 20 de diciembre de 2026 con asistencia de Claude (Anthropic). **Estado: instalado el 20 de
diciembre de 2026, con restauración probada ese día.**
Opción elegida por Armando el 17 de diciembre: copia diaria cifrada a Cloud Storage.

**Qué se copia:** los envíos de los formularios (`*.jsonl`), la base del directorio, `/var/lib/directorio-publico`,
`/etc/caddy`, las unidades de systemd y la rotación del registro. **Qué no:** `/etc/formularios.env` y
`/etc/denue.env`, porque guardan claves.

**Cómo queda:** todos los días a las 03:00 (centro de México), cifrada con AES-256, en el bucket privado
`respaldo-piloto-web-armando-2026`. La VM solo puede crear copias, no leerlas ni borrarlas. Se borran a los 30 días.

## Antes de empezar

- Crea una frase de 16 caracteres o más y guárdala en tu gestor de contraseñas. **Sin ella, las copias no se pueden
  abrir.** No la pongas en Docs, Drive, Notion ni en un chat.
- El paso 1 detiene la VM 1 o 2 minutos: el piloto y los formularios no responden en ese rato.

## Pasos (en [Cloud Shell](https://shell.cloud.google.com/?project=piloto-web-armando-2026&show=terminal))

```bash
rm -rf ~/am && git clone -q --depth 1 https://github.com/atapia9/acambaro-modelo.git ~/am && cd ~/am/deploy/respaldo
bash 1-nube.sh
```

Pide escribir `DETENER` antes de tocar la VM. Cuando el piloto responda otra vez:

```bash
gcloud compute ssh piloto-web --zone=us-central1-a --command='rm -rf ~/respaldo && mkdir ~/respaldo'
gcloud compute scp --zone=us-central1-a respaldo-piloto.* 2-instalar.sh piloto-web:~/respaldo/
gcloud compute ssh piloto-web --zone=us-central1-a -- -t 'sudo bash ~/respaldo/2-instalar.sh'
bash 3-restaurar-prueba.sh
```

Corre el último siempre en Cloud Shell: macOS normalmente no trae `gpg`, y así los datos personales no pasan por la Mac.

C7 queda cumplido si el último termina con «OK todos los archivos coinciden», «Base: ok» y el número de líneas de los
`.jsonl` coincide con el que mostró el paso 2 (la VM puede tener alguna más si llegó un envío después).

## Uso diario

| Para | Comando (en la VM) |
| :--- | :--- |
| Ver la última copia | `journalctl -u respaldo-piloto.service -n 5` |
| Hacer una copia ahora | `sudo systemctl start respaldo-piloto.service` |
| Desactivarlo | `sudo systemctl disable --now respaldo-piloto.timer` |

No avisa por correo si falla: se revisa cada semana (Doc 04, indicador T2).

Prueba de los scripts sin tocar Google Cloud: `bash deploy/respaldo/pruebas/probar.sh`.
