# Desktop app (no coding for end users)

End users run **`BackgroundRemoval.exe`** (Windows) after you give them the built files. They do **not** need Python or the terminal.

### Rough download size (MB)

The built **`BackgroundRemoval.exe`** is **not** a tiny utility. PyInstaller packs **Python + Flask + Pillow + ONNX Runtime + rembg + dependencies**. Expect roughly **~400 MB to 900 MB** for the single `.exe` (varies with Python/rembg/onnx versions and build flags). After the first run, Windows may also use **extra disk space** in temp while the app runs.

The **AI model** rembg uses (~**150–200 MB**) is **not** always inside the `.exe`; often it is **downloaded on first use** (so the `.exe` can be a bit smaller, but the **first launch needs internet** unless you ship the model files separately — advanced).

### What “design” the desktop app uses

There is **no separate Windows-only UI** (no WinForms/XAML redesign). The desktop build opens a **native window** that shows the **same screen as the web app**: tabs (Single / Batch), card layout, sliders, file preview — powered by **pywebview** (Edge **WebView2** on Windows). So the **look and behavior match** `http://127.0.0.1:…/upload` in a browser, just inside a window.

### Installer with a real setup wizard (recommended for clients)

We ship an **Inno Setup** installer that looks like a normal Windows app:

- **Modern wizard** (Inno “modern” style)
- **Branded side panel** — purple gradient + title (“Background Removal / Local AI cutout”), matching the web app colors (`build/windows/branding/*.bmp`, regenerated with `scripts/generate_installer_branding.py`)
- Installs to **Program Files**, **Start menu** entry, optional **desktop icon**, **uninstaller** in Settings → Apps

**What you send:** **`BackgroundRemoval-Setup.exe`** (from the GitHub Actions artifact **`BackgroundRemoval-Installer`**). The user **double-clicks → Next → Install** like any standard Windows program. No Python required.

**Portable option:** you can still share only **`BackgroundRemoval.exe`** (artifact **`BackgroundRemoval-portable-exe`**) if you prefer a single file without an installer.

**Still mention** **`INSTALL_WINDOWS.txt`** (copied into the install folder) for WebView2 / SmartScreen notes.

---

## Test on your Mac (right now)

You **cannot** build a Windows `.exe` on macOS with PyInstaller (Windows builds need a Windows machine or CI).

**On Mac, test the same desktop experience:**

```bash
cd /path/to/toos
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt -r requirements-desktop.txt
python run_desktop.py
```

A window opens with the same UI as the browser. This confirms **pywebview + Flask** before you ship a Windows build.

---

## Build for Windows (for clients)

### Option A — GitHub Actions (best if you only have a Mac)

1. Push this repo to **GitHub**.
2. Start a build (pick one):
   - **Actions** → **“Build Windows EXE and Installer”** → **Run workflow** — when it finishes, download **Artifacts** (installer + portable) if you want files only from CI.
   - **Or** ship a version without downloading Artifacts: create a tag whose name starts with **`v`** and push it, for example:
     ```bash
     git tag v1.0.1
     git push origin v1.0.1
     ```
     The same workflow runs and **attaches** **`BackgroundRemoval-Setup.exe`**, **`BackgroundRemoval.exe`**, and **`INSTALL_WINDOWS.txt`** to the **GitHub Release** for that tag. Share the **Releases** page link; users get the installers from **Assets**, not from you re-uploading zip files.
3. If you used **Run workflow** only, download artifacts:
   - **`BackgroundRemoval-Installer`** → contains **`BackgroundRemoval-Setup.exe`** (give this to clients for a normal install).
   - **`BackgroundRemoval-portable-exe`** → folder with **`BackgroundRemoval.exe`** + **`INSTALL_WINDOWS.txt`** (portable).

The build runs on **Microsoft’s Windows servers** (free for public repos on GitHub). You do not need a Windows PC.

**Production / fewer SmartScreen warnings:** unsigned `.exe` files are normal for open-source builds; Windows and Edge warn until the file builds reputation. For a **signed** build (shows your company name), buy a **standard Authenticode** certificate from a public CA, export a **`.pfx`**, add repo **Variables** `ENABLE_WINDOWS_SIGNING=true` and **Secrets** `WINDOWS_PFX_BASE64` (base64 of the pfx) and `WINDOWS_PFX_PASSWORD`. The workflow signs when that variable is set.

### Option B — Windows PC or VM

```cmd
py -3 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt -r requirements-desktop.txt -r requirements-build.txt
python scripts\generate_installer_branding.py
pyinstaller build_exe.spec
copy build\windows\INSTALL_WINDOWS.txt dist\INSTALL_WINDOWS.txt
```

Install **Inno Setup 6** from [jrsoftware.org](https://jrsoftware.org/isdl.php), then compile:

```cmd
"C:\Program Files (x86)\Inno Setup 6\ISCC.exe" build\windows\installer.iss
```

Output: **`dist-installer\BackgroundRemoval-Setup.exe`** and **`dist\BackgroundRemoval.exe`**.

---

## What you give non-technical users

| Deliverable | Purpose |
|-------------|--------|
| **`BackgroundRemoval-Setup.exe`** | **Best:** Next/Next/Install wizard, Start menu, uninstaller |
| **`BackgroundRemoval.exe`** | Portable: double-click only (no installer) |
| **`INSTALL_WINDOWS.txt`** | WebView2 + SmartScreen tips |

First launch may **download the AI model** once (~200 MB) if it is not bundled — internet needed that first time.

---

## Requirements on Windows PCs

- **Windows 10/11** (64-bit).
- **WebView2** — usually already installed; if the window is blank, see `INSTALL_WINDOWS.txt`.

---

## Technical notes

- **Source entry:** `run_desktop.py` (Flask on localhost + embedded browser window).
- **Spec file:** `build_exe.spec` (PyInstaller one-file build).
- **Installer script:** `build/windows/installer.iss` (Inno Setup 6).
- **Wizard graphics:** `scripts/generate_installer_branding.py` → `build/windows/branding/*.bmp`.
- **Offline processing:** same as the web app — local rembg/ONNX; no paid AI API.

## Online vs offline

- **Processing:** works offline after the model is cached.
- **First run:** may need internet to **download the model** unless you ship the model files with the app (advanced).
