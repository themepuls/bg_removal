# Background removal service

Flask microservice that removes image backgrounds with [rembg](https://github.com/danielgatis/rembg) and returns a PNG with transparency.

### What this does (and does not) do

rembg is trained for **salient foreground vs background**: it keeps whatever it considers the main subject and makes the rest transparent. In photos of **people holding a product**, the model almost always treats **people + product** as one foreground. It does **not** understand “remove the people but keep the bag.” For that you need a **product-only shot**, **manual masking**, or a **different tool** (e.g. interactive segmentation / an e‑commerce-specific pipeline).

You can try another rembg model via `REMBG_MODEL` (edges and detail may change; it still will not reliably solve “remove people, keep held object”).

## Setup

From the **project root** (`toos/`, parent of the `services/` package):

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

The first call to `/remove-bg` downloads rembg’s ONNX model (one-time, ~176MB). `GET /health` does not load the model. `onnxruntime` is listed in `requirements.txt` because some environments do not pull it in as a transitive dependency.

### Production (go live)

Do not use the dev server on the public internet. See **[DEPLOY.md](../../DEPLOY.md)** in the project root for **Gunicorn**, **Docker**, **nginx**, and **PaaS** (Railway, Render, Fly.io, etc.).

### Sending to a client

See **[CLIENT_SETUP.md](../../CLIENT_SETUP.md)** in the project root — what to zip, what to omit (`.venv`), and how they run it on **Mac / Windows / Linux**.

## Run

Still from the project root so `services` is importable:

```bash
python3 run_bg_removal.py
```

On macOS, `python` may not exist — use **`python3`**, or activate the venv first (`source .venv/bin/activate`), which provides a `python` command.

Alternatively: `export PYTHONPATH="."` and `python3 -m services.background_removal.app`

If **`BG_REMOVAL_PORT` is not set** and **5050 is busy**, the app automatically tries **5051, 5052, …** up to **5069** and prints which port it chose. To force a specific port (and exit if it is taken), set `BG_REMOVAL_PORT`.

Or with Flask’s CLI:

```bash
export PYTHONPATH="."
export FLASK_APP=services.background_removal.app:create_app
flask run --host 127.0.0.1 --port 5050
```

- **Health:** `GET http://127.0.0.1:5050/health`
- **Browser upload (local):** `GET http://127.0.0.1:5050/upload` — pick a file, preview result, download PNG
- **Remove background:** `POST http://127.0.0.1:5050/remove-bg`  
  - `multipart/form-data`, field name **`image`** (file)  
  - Optional **`removal_strength`** (0–100, default 100): lower values blend the original image back in (softer removal).  
  - Response: `image/png` body
- **Batch:** `POST http://127.0.0.1:5050/remove-bg-batch`  
  - `multipart/form-data`, field name **`images`** — append **one file per part** (same name each time; up to **`BG_REMOVAL_MAX_BATCH`**, default 100)  
  - Response: **`application/zip`** — PNGs only (`001_name.png`, …). If every file fails → **400** JSON with a `failed` list.  
  - For large batches, raise **`BG_REMOVAL_MAX_UPLOAD_MB`** so the whole request fits under Flask’s body limit.

### Environment variables

| Variable | Default | Purpose |
|----------|---------|---------|
| `BG_REMOVAL_HOST` | `127.0.0.1` | Bind address (`python3 -m …` only) |
| `BG_REMOVAL_PORT` | `5050` | Port (`python3 -m …` only) |
| `BG_REMOVAL_MAX_UPLOAD_MB` | `25` | Max request body size (increase for batch uploads, e.g. `200`) |
| `BG_REMOVAL_MAX_BATCH` | `100` | Max number of files per `/remove-bg-batch` request |
| `BG_REMOVAL_MAX_LONG_SIDE` | `2048` | Longest edge (px) before rembg (downscales larger images) |
| `BG_REMOVAL_TEMP_THRESHOLD_BYTES` | `8388608` | Stream large bodies via a temp file (then delete) |
| `CORS_ORIGINS` | `*` | CORS allowed origins for `/remove-bg` (comma-separated or `*` ) |
| `BG_REMOVAL_RELOAD` | (off) | Set to `1` to enable Flask’s file reloader (dev only; leave off if you see `No module named app`) |
| `REMBG_MODEL` | `u2net` | rembg model name (restart server after change). Examples: `u2net`, `isnet-general-use`, `birefnet-general`, `silueta`. See [rembg sessions](https://github.com/danielgatis/rembg). |

### Example (curl)

```bash
curl -sS -X POST -F "image=@/path/to/photo.jpg" \
  -o output.png http://127.0.0.1:5050/remove-bg
```

Batch (repeat `-F` for each file):

```bash
curl -sS -X POST \
  -F "images=@/path/to/a.jpg" \
  -F "images=@/path/to/b.jpg" \
  -o batch.zip http://127.0.0.1:5050/remove-bg-batch
```

### Port already in use (`Address already in use`)

Something else is bound to **5050** (often an old instance of this app). Either stop it (**Ctrl+C** in that terminal), find the process with `lsof -i :5050` and quit it, or run on another port:

```bash
BG_REMOVAL_PORT=5051 python3 run_bg_removal.py
```

Then open `http://127.0.0.1:5051/upload`.

**Still 404 on `/upload`?** Another program may be using that port. Check which process it is:

```bash
lsof -i :5051
```

Stop it, then start this app again. Confirm you are running **this** service: responses include header `X-BG-Removal-Service: 1`:

```bash
curl -sI http://127.0.0.1:5051/health | grep -i X-BG
```

If that header is missing, the server on that port is not `services.background_removal.app`.

Production deployments should sit behind a reverse proxy (HTTPS, rate limits, auth) rather than exposing this process directly.
