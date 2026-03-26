#!/usr/bin/env python3
"""Start the background-removal Flask app from repo root (no PYTHONPATH needed).

Run:  python3 run_bg_removal.py
(On macOS, `python` is often missing — use python3, or `source .venv/bin/activate` then `python`.)

After changing the /upload page, restart this process, then hard-refresh the browser (Cmd+Shift+R / Ctrl+Shift+R) so the new HTML/CSS loads.

If the log says port 5050 is in use and picks 5051/5052, open that URL — not :5050 (another app). If BG_REMOVAL_PORT=5052 fails “already in use”, the server is already running: use http://127.0.0.1:5052/upload or run  lsof -i :5052  then  kill <pid>  to free it.
"""

import os
import runpy
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

_batch_env = os.environ.get("BG_REMOVAL_MAX_BATCH", "").strip()
if _batch_env:
    print(
        "\n  NOTE: BG_REMOVAL_MAX_BATCH is set to",
        repr(_batch_env),
        "in this shell/IDE.\n"
        "  The upload page uses that number as the batch cap (so you may still see 50).\n"
        "  For the project default of 100, run:  unset BG_REMOVAL_MAX_BATCH\n"
        "  then start this script again in the **same** terminal.\n",
    )

# run_module (not run_path) so Werkzeug’s reloader can restart correctly if BG_REMOVAL_RELOAD=1.
print("Starting module: services.background_removal.app")
runpy.run_module("services.background_removal.app", run_name="__main__", alter_sys=False)
