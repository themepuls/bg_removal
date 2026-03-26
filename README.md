# bg_removal

Background removal (**toos**) — Flask service + optional desktop window for **local** background removal (rembg / ONNX — **no paid AI API**). Public repo: `https://github.com/themepuls/bg_removal`

## Why there is no `.exe` in this folder

The **Windows `.exe`** is **not stored in Git**. It is **generated** when you build (PyInstaller). Build outputs go to **`dist/`** and **`dist-installer/`**, which are **ignored** by Git so the repo stays small.

You will only see an `.exe` **after** you build, or **after** you download it from GitHub Actions.

## How to get `BackgroundRemoval.exe` or `BackgroundRemoval-Setup.exe`

| You have… | Do this |
|-----------|---------|
| **Only a Mac** | Push the repo to **GitHub** → **Actions** → run **“Build Windows EXE and Installer”** → download the **Artifacts** (contains the `.exe` / installer). |
| **A Windows PC** | Install Python 3.11+, then from this folder run the commands in **`DESKTOP.md`** (PyInstaller + optional Inno Setup). |

Details: **`DESKTOP.md`**

## Run locally without an `.exe` (development)

From the project root:

```bash
python3 run_bg_removal.py
```

Or desktop window:

```bash
pip install -r requirements.txt -r requirements-desktop.txt
python run_desktop.py
```

API docs: **`services/background_removal/README.md`**
