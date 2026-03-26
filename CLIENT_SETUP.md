# Handing this project to a client

## What you send them

Send **one** of these (not both required):

1. **ZIP file** of the project folder (`toos`), **excluding** the `.venv` folder if it exists (that folder is huge and only works on your machine).
2. **GitHub link** so they can run `git clone <url>`.

**Include these files/folders** (minimum):

- `requirements.txt`
- `run_bg_removal.py`
- `wsgi.py` (only if they will use production hosting later)
- `services/` (whole folder)
- `DEPLOY.md` / `CLIENT_SETUP.md` (optional but helpful)

**Do not send:** `.venv` (they will create their own).

---

## What the client needs installed first

- **Python 3.10 or newer** (3.11 recommended)  
  - Check: `python3 --version` (Mac/Linux) or `py -3 --version` (Windows)

---

## How the client runs it (development / local use)

### Mac or Linux

```bash
cd /path/to/toos
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 run_bg_removal.py
```

Then open the URL printed in the terminal, for example:

`http://127.0.0.1:5050/upload`

(If port **5050** is busy, the script may pick **5051**, **5052**, etc. — use the link it prints.)

Stop the server: press **Ctrl+C** in that terminal.

### Desktop window (optional — no browser tab)

Same app in a **native window** (Windows / Mac / Linux):

```bash
pip install -r requirements.txt -r requirements-desktop.txt
python run_desktop.py
```

Details: see **`DESKTOP.md`**.

**Windows users without Python:** give them **`BackgroundRemoval-Setup.exe`** (installer wizard — best) or **`BackgroundRemoval.exe`** (portable). Build both via GitHub Actions — see **`DESKTOP.md`**. Include **`INSTALL_WINDOWS.txt`** or the same notes in email.

### Windows (Command Prompt or PowerShell)

```cmd
cd C:\path\to\toos
py -3 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python run_bg_removal.py
```

If `python` is not found after activating the venv, use:

```cmd
.venv\Scripts\python.exe run_bg_removal.py
```

Open the URL shown (usually `http://127.0.0.1:5050/upload`).

---

## First-time note

The **first** background removal request may take **several minutes** while the AI model downloads (one-time, roughly ~200 MB). After that it should be faster.

---

## Putting it on a public website (production)

Local `run_bg_removal.py` is **not** meant for the public internet. For a live site, use **Gunicorn** + a proper host — see **`DEPLOY.md`**.

---

## Quick checks if something fails

| Problem | What to try |
|--------|-------------|
| `python3` not found | Install Python from [python.org](https://www.python.org/downloads/) (Windows: tick “Add Python to PATH”). |
| `pip install` errors | Upgrade pip: `python3 -m pip install --upgrade pip` then retry. |
| Port in use | Set a port: `BG_REMOVAL_PORT=5055 python3 run_bg_removal.py` (Mac/Linux). Windows: `set BG_REMOVAL_PORT=5055` then run. |
| Page won’t load | Use the **exact** `http://127.0.0.1:PORT` from the terminal, not an old bookmark. |

---

## API (for developers integrating their site)

- **Single image:** `POST /remove-bg` — form field **`image`** (file).  
- **Batch:** `POST /remove-bg-batch` — repeated field **`images`**.  
- **Health:** `GET /health`

Details: `services/background_removal/README.md`.
