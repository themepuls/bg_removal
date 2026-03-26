# Production deployment

Do **not** use `python3 run_bg_removal.py` or Flask’s development server in production. Use **Gunicorn** (or another WSGI server) behind **HTTPS** (nginx, Caddy, or your host’s load balancer).

## What you need

- **RAM**: plan for **~1.5–2 GB+** per server process (rembg + ONNX). Start with **1 worker**; extra workers multiply memory.
- **Disk**: first run downloads the model (order of **~200 MB**); ensure enough space and a writable home/cache if needed.
- **Timeouts**: image processing can take **tens of seconds** (first request longer). Use **≥ 120–300 s** upstream timeouts.

## Option A — VPS (DigitalOcean, Hetzner, AWS EC2, etc.)

1. **Push code** to GitHub (or copy files to the server).
2. On the server (Ubuntu example):

   ```bash
   sudo apt update && sudo apt install -y python3-venv nginx
   cd /var/www/toos   # or your path
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

3. **Systemd** service `/etc/systemd/system/bg-removal.service`:

   ```ini
   [Unit]
   Description=Background removal API
   After=network.target

   [Service]
   User=www-data
   WorkingDirectory=/var/www/toos
   Environment=PYTHONPATH=/var/www/toos
   Environment=BG_REMOVAL_HOST=127.0.0.1
   Environment=BG_REMOVAL_PORT=8000
   ExecStart=/var/www/toos/.venv/bin/gunicorn \
     --bind 127.0.0.1:8000 \
     --workers 1 \
     --worker-class gthread \
     --threads 4 \
     --timeout 300 \
     wsgi:app
   Restart=always

   [Install]
   WantedBy=multi-user.target
   ```

   Adjust `User` and paths. For uploads over **25 MB**, set e.g. `Environment=BG_REMOVAL_MAX_UPLOAD_MB=100`.

   ```bash
   sudo systemctl daemon-reload
   sudo systemctl enable --now bg-removal.service
   ```

4. **nginx** reverse proxy (TLS with Let’s Encrypt via `certbot`):

   ```nginx
   client_max_body_size 100M;

   location / {
       proxy_pass http://127.0.0.1:8000;
       proxy_http_version 1.1;
       proxy_set_header Host $host;
       proxy_set_header X-Real-IP $remote_addr;
       proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
       proxy_set_header X-Forwarded-Proto $scheme;
       proxy_read_timeout 300s;
       proxy_send_timeout 300s;
   }
   ```

5. Open **HTTPS** only for browser traffic; call **`POST /remove-bg`** from your site’s **backend** when possible (e.g. WordPress `wp_remote_post`), not from untrusted client-only JS if you want to avoid abuse.

## Option B — Docker (any cloud with containers)

From the **repo root**:

```bash
docker build -t bg-removal .
docker run -p 8080:8080 -e BG_REMOVAL_MAX_UPLOAD_MB=100 bg-removal
```

Put nginx or your platform’s HTTPS in front. Map **`PORT`** if the platform injects it:

```bash
docker run -p 8080:8080 -e PORT=8080 ...
```

For platforms that expect `$PORT`, override the command to bind `0.0.0.0:$PORT` (see your host’s docs).

## Option C — PaaS (Railway, Render, Fly.io)

1. Connect the **GitHub repo**.
2. **Build**: use the `Dockerfile` or set build to `pip install -r requirements.txt` and root directory to the repo root.
3. **Start command** (if not Docker):

   ```bash
   gunicorn --bind 0.0.0.0:$PORT --workers 1 --worker-class gthread --threads 4 --timeout 300 wsgi:app
   ```

4. Set **instance RAM** to at least **2 GB** if the platform allows.
5. Set env vars as needed: `BG_REMOVAL_MAX_UPLOAD_MB`, `CORS_ORIGINS` (specific origins, not `*`, if browsers call you directly), `REMBG_MODEL`, etc.

## Free hosting (what can actually work)

This app needs **~1.5–2 GB RAM** and **long timeouts**. Most “free” app platforms give **~512 MB**, **sleep after idle**, and **short timeouts**, so **rembg often will not run** there. Realistic $0 options:

### 1) Oracle Cloud **Always Free** VM (strongest free option)

Oracle’s **Always Free** tier includes **ARM (Ampere) VMs** with enough RAM for this stack (offering details change — confirm on their site).

1. Create an account: [Oracle Cloud Free Tier](https://www.oracle.com/cloud/free/).
2. Create an **Ubuntu** VM using an **Always Free eligible** shape (ARM `VM.Standard.A1.Flex` is common).
3. In the cloud **security list / NSG**, allow **22** (SSH), **80**, **443**.
4. SSH in and follow **Option A — VPS** above (venv, `gunicorn`, systemd, nginx, Let’s Encrypt).

**Note:** The VM is **ARM64**. Python wheels for `onnxruntime` / `rembg` usually support `linux_aarch64`. If anything fails to build, use the repo **`Dockerfile`** on the ARM machine (`docker build` may be slower first time).

### 2) Your PC + **Cloudflare Tunnel** (no server bill)

You run Gunicorn on your computer; Cloudflare gives a **public HTTPS URL** (or your domain on a free Cloudflare plan).

1. Locally: `gunicorn --bind 127.0.0.1:8000 --workers 1 --worker-class gthread --threads 4 --timeout 300 wsgi:app` (from repo root, venv active).
2. Install [cloudflared](https://developers.cloudflare.com/cloudflare-one/connections/connect-apps/install-and-setup/installation/), then e.g. quick tunnel:  
   `cloudflared tunnel --url http://127.0.0.1:8000`  
   (For a stable name / your domain, set up a **named tunnel** in the Cloudflare dashboard.)

**Tradeoffs:** Your machine must stay **on**; traffic uses your **home bandwidth**; not ideal for heavy public traffic.

### Usually **not** suitable on a $0 tier

| Service | Why |
|--------|-----|
| **Render / Railway** (free) | Small RAM, sleep, timeouts → model + inference often fail. |
| **GitHub Pages** | Static sites only — cannot run Python/rembg. |

**GitHub** is still free for **storing code**; you need one of the **compute** options above (or a paid small VPS) to run the API.

## Health check

Use **`GET /health`** for load balancers (returns JSON with `status` and `max_batch`).

## Security checklist

- HTTPS in front of the app.
- **Rate limiting** at the proxy or WAF (upload endpoints are abuse-prone).
- Restrict **`CORS_ORIGINS`** if you expose the API to browsers.
- Keep dependencies updated (`pip list --outdated` / image rebuilds).
