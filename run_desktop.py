#!/usr/bin/env python3
"""
Desktop shell: local Flask + embedded browser window (pywebview).

Windows / macOS / Linux. From repo root:
  pip install -r requirements.txt -r requirements-desktop.txt
  python run_desktop.py

Requires Microsoft Edge WebView2 Runtime on Windows (usually preinstalled on Win11).
"""

from __future__ import annotations

import os
import socket
import sys
import threading
import time
import urllib.error
import urllib.request

def _app_root() -> str:
    # PyInstaller onefile/onedir: bundle lives under sys._MEIPASS
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return str(sys._MEIPASS)
    return os.path.dirname(os.path.abspath(__file__))


_ROOT = _app_root()
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)
os.chdir(_ROOT)


def _free_port() -> int:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(("127.0.0.1", 0))
    port = int(s.getsockname()[1])
    s.close()
    return port


def _wait_for_health(port: int, timeout_s: float = 30.0) -> None:
    url = f"http://127.0.0.1:{port}/health"
    deadline = time.monotonic() + timeout_s
    last_err = None
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1.0) as r:
                if r.status == 200:
                    return
        except (urllib.error.URLError, OSError) as e:
            last_err = e
            time.sleep(0.15)
    raise RuntimeError(f"Server did not become ready at {url}: {last_err!r}")


def _run_flask(app, port: int) -> None:
    app.run(host="127.0.0.1", port=port, threaded=True, use_reloader=False)


def main() -> None:
    try:
        import webview
    except ImportError as e:
        print(
            "Missing dependency: pywebview\n"
            "Install with:\n"
            "  pip install -r requirements.txt -r requirements-desktop.txt",
            file=sys.stderr,
        )
        raise SystemExit(1) from e

    from services.background_removal.app import app as flask_app

    port = _free_port()
    t = threading.Thread(target=_run_flask, args=(flask_app, port), daemon=True)
    t.start()
    _wait_for_health(port)

    url = f"http://127.0.0.1:{port}/upload"
    webview.create_window(
        "Remove background",
        url,
        width=480,
        height=920,
        min_size=(400, 600),
    )
    webview.start(debug=False)


if __name__ == "__main__":
    main()
