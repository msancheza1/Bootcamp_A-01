# Despliegue en EC2

1. En una cuenta autorizada habilita MFA y configura una alerta de presupuesto. Usa una instancia Ubuntu en la región del equipo y un Security Group con HTTPS 443, HTTP 80 para redirección y validación de certificados, y SSH 22 restringido a la IP administrativa. Conserva el puerto 8000 en loopback.
2. Instala Git, Python 3.11+ con `venv`, Node.js 22.12+ y NGINX. Coloca el código en `/opt/carsystem`. Crea un usuario de sistema `carsystem` y una carpeta persistente `/var/lib/carsystem` de su propiedad, con permisos 0700. Compila e instala desde la raíz del repositorio.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
npm --prefix frontend ci
npm --prefix frontend run build
```

3. Crea `/opt/carsystem/.env` con permisos 0600 y propietario `carsystem`, usa `APP_ENV=production`, `DATABASE_URL=sqlite:////var/lib/carsystem/carsystem.db` y una clave `SECRET_KEY` aleatoria de 32 caracteres o más. Conserva el Excel autorizado en un lugar privado. Ejecuta como el usuario del servicio `.venv/bin/python -m backend.app.cli init --source /ruta/privada/DATOS.xlsx`. Crea las cuentas con el comando `user`.
4. Instala la unidad en `/etc/systemd/system/carsystem.service` y ejecuta `sudo systemctl daemon-reload` y `sudo systemctl enable --now carsystem`.

```ini
[Unit]
Description=Carsystem 360
After=network.target

[Service]
User=carsystem
Group=carsystem
WorkingDirectory=/opt/carsystem
ExecStart=/opt/carsystem/.venv/bin/python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --workers 1
Restart=on-failure
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ReadWritePaths=/var/lib/carsystem

[Install]
WantedBy=multi-user.target
```

5. Apunta un dominio al servidor, instala un certificado válido con Certbot y deja el bloque 80 solo para redirección y la validación del certificado. Ajusta el nombre y las rutas al certificado real.

```nginx
server {
    listen 80;
    server_name carsystem.ejemplo.org;
    return 301 https://$host$request_uri;
}
server {
    listen 443 ssl;
    server_name carsystem.ejemplo.org;
    ssl_certificate /etc/letsencrypt/live/carsystem.ejemplo.org/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/carsystem.ejemplo.org/privkey.pem;
    location / {
        client_max_body_size 64k;
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto https;
    }
}
```

Valida con `sudo nginx -t`, recarga NGINX y consulta `/api/health` por HTTPS. Prueba entrada de asesor y gerencia, obtención de datos en Power BI y callbacks autorizados de Make. Restringe el archivo de respaldo con los mismos permisos que el original.

```bash
.venv/bin/python -m backend.app.cli backup /var/lib/carsystem/copia-2026-12-06.db
.venv/bin/python -m backend.app.cli restore /var/lib/carsystem/copia-2026-12-06.db /var/lib/carsystem/restaurada.db
```

Para activar la copia, detén el servicio, ajusta `DATABASE_URL` a la base restaurada, confirma el propietario y los permisos, reinicia y comprueba el flujo. Al terminar la evaluación, desactiva los escenarios externos, rota o revoca claves, detén el servicio, elimina acceso público del Security Group y retira los recursos según el acuerdo del equipo.
