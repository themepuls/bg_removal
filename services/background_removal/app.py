"""Flask app: POST /remove-bg — returns PNG with transparent background."""

from __future__ import annotations

import errno
import os
import socket
import sys
import tempfile
import threading
import zipfile

from flask import Flask, Response, after_this_request, redirect, request, send_file
from flask_cors import CORS

from services.background_removal.processor import (
    read_upload_payload,
    remove_background,
    validate_mimetype,
)


def _parse_removal_strength(form) -> int:
    """Form field removal_strength (or strength), 0–100; default 100 = full cutout."""
    raw = form.get("removal_strength") or form.get("strength") or "100"
    if isinstance(raw, (list, tuple)):
        raw = raw[0] if raw else "100"
    raw = str(raw).strip()
    if not raw:
        return 100
    try:
        v = int(float(raw))
    except ValueError:
        return 100
    return max(0, min(100, v))


# Cap upload size (Flask returns 413 when exceeded).
_DEFAULT_MAX_MB = 25
_max_mb = int(os.environ.get("BG_REMOVAL_MAX_UPLOAD_MB", str(_DEFAULT_MAX_MB)))

# Lazy init: first /remove-bg loads rembg once; avoids blocking import / health on model download.
_rembg_session = None
_rembg_lock = threading.Lock()
# One shared ONNX session: serialize inference across threads/requests.
_infer_lock = threading.Lock()

_DEFAULT_MAX_BATCH = 100
_max_batch = int(os.environ.get("BG_REMOVAL_MAX_BATCH", str(_DEFAULT_MAX_BATCH)))


def _get_rembg_session():
    global _rembg_session
    if _rembg_session is not None:
        return _rembg_session
    with _rembg_lock:
        if _rembg_session is None:
            from rembg import new_session

            model = os.environ.get("REMBG_MODEL", "u2net").strip() or "u2net"
            print(f"rembg model: {model} (set REMBG_MODEL to switch; restart after change)")
            _rembg_session = new_session(model_name=model)
    return _rembg_session


def _cors_origins():
    raw = os.environ.get("CORS_ORIGINS", "*").strip()
    if raw == "*":
        return "*"
    parts = [p.strip() for p in raw.split(",") if p.strip()]
    return parts or "*"


def _zip_stem(filename: str) -> str:
    base = os.path.basename(filename or "") or "image"
    base = "".join(c if c.isalnum() or c in "._-" else "_" for c in base)
    base = base.strip("._") or "image"
    lower = base.lower()
    for ext in (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tiff", ".heic"):
        if lower.endswith(ext):
            base = base[: -len(ext)]
            break
    return base[:80] if len(base) > 80 else base


# Browser upload UI — __MAX_BATCH__ replaced at serve time (see BG_REMOVAL_MAX_BATCH).
_UPLOAD_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Cache-Control" content="no-cache, no-store, must-revalidate">
<meta http-equiv="Pragma" content="no-cache">
<meta http-equiv="Expires" content="0">
<title>Remove background · toos</title>
<style>
:root {
  --bg: #eef2f7;
  --surface: #ffffff;
  --text: #0f172a;
  --muted: #64748b;
  --accent: #4338ca;
  --accent-dim: #e0e7ff;
  --accent-hover: #3730a3;
  --danger: #b91c1c;
  --danger-bg: #fef2f2;
  --radius: 14px;
  --shadow: 0 10px 40px -12px rgba(15, 23, 42, 0.15);
  --font: ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  min-height: 100vh;
  font-family: var(--font);
  color: var(--text);
  background: linear-gradient(165deg, #eef2f7 0%, #e2e8f0 50%, #f1f5f9 100%);
  padding: 1.5rem 1rem 3rem;
}
.wrap { max-width: 440px; margin: 0 auto; }
.card {
  background: var(--surface);
  border-radius: var(--radius);
  box-shadow: var(--shadow);
  padding: 1.75rem 1.5rem 1.5rem;
  border-top: 4px solid var(--accent);
  position: relative;
}
h1 {
  font-size: 1.35rem;
  font-weight: 700;
  letter-spacing: -0.02em;
  margin: 0 0 0.35rem;
}
.sub { color: var(--muted); font-size: 0.875rem; margin: 0 0 1.25rem; line-height: 1.45; }
.hint {
  font-size: 0.8125rem;
  color: var(--muted);
  line-height: 1.5;
  margin: 0 0 1.25rem;
  padding: 0.85rem 1rem;
  background: #f8fafc;
  border-radius: 10px;
  border: 1px solid #e2e8f0;
}
.tabs {
  display: flex;
  gap: 0.35rem;
  margin-bottom: 1.25rem;
  padding: 0.25rem;
  background: #f1f5f9;
  border-radius: 10px;
}
.tabs button {
  flex: 1;
  border: none;
  padding: 0.55rem 0.75rem;
  font-size: 0.875rem;
  font-weight: 600;
  font-family: inherit;
  border-radius: 8px;
  cursor: pointer;
  color: var(--muted);
  background: transparent;
  transition: background 0.15s, color 0.15s;
}
.tabs button[aria-selected="true"] {
  background: var(--surface);
  color: var(--accent);
  box-shadow: 0 1px 3px rgba(0,0,0,0.06);
}
.panel { display: none; }
.panel.active { display: block; }
label.lbl { display: block; font-size: 0.8rem; font-weight: 600; color: var(--muted); margin-bottom: 0.35rem; }
.filebox {
  display: block;
  position: relative;
  border: 2px dashed #94a3b8;
  border-radius: 10px;
  padding: 1.25rem 0.85rem;
  text-align: center;
  cursor: pointer;
  transition: border-color 0.15s, background 0.15s, box-shadow 0.15s;
  margin-bottom: 0.75rem;
  background: #fafbfc;
}
.filebox:hover {
  border-color: var(--accent);
  background: var(--accent-dim);
  box-shadow: inset 0 0 0 1px rgba(67, 56, 202, 0.15);
}
.filebox input {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  opacity: 0;
  cursor: pointer;
  font-size: 0;
}
.filebox span { font-size: 0.8125rem; color: var(--muted); }
.filebox strong { color: var(--text); }
.control-row {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  margin-bottom: 0.65rem;
  flex-wrap: wrap;
}
.control-row input[type="number"] {
  width: 4.5rem;
  padding: 0.45rem 0.5rem;
  border: 1px solid #cbd5e1;
  border-radius: 8px;
  font-size: 0.9rem;
  font-family: inherit;
}
.control-row input[type="range"] {
  flex: 1;
  min-width: 120px;
  accent-color: var(--accent);
}
.meta { font-size: 0.8125rem; color: var(--muted); margin: 0.35rem 0 0.85rem; min-height: 1.25em; }
.meta strong { color: var(--accent); }
.btn {
  width: 100%;
  border: none;
  padding: 0.7rem 1rem;
  font-size: 0.9rem;
  font-weight: 600;
  font-family: inherit;
  border-radius: 10px;
  cursor: pointer;
  background: var(--accent);
  color: #fff;
  transition: background 0.15s, transform 0.05s;
}
.btn:hover { background: var(--accent-hover); }
.btn:active { transform: scale(0.99); }
.btn:disabled { opacity: 0.55; cursor: not-allowed; }
.status { font-size: 0.8125rem; color: var(--muted); margin-top: 0.85rem; min-height: 1.25em; }
.err {
  color: var(--danger);
  background: var(--danger-bg);
  border-radius: 8px;
  padding: 0.65rem 0.75rem;
  font-size: 0.8125rem;
  margin-top: 0.65rem;
  white-space: pre-wrap;
  display: none;
}
.err.show { display: block; }
#out { margin-top: 1rem; }
#out img {
  max-width: 100%;
  border-radius: 10px;
  background: repeating-conic-gradient(#e2e8f0 0% 25%, #fff 0% 50%) 50% / 14px 14px;
  box-shadow: 0 4px 14px rgba(0,0,0,0.08);
}
.dl { display: inline-block; margin-top: 0.65rem; font-size: 0.875rem; font-weight: 600; color: var(--accent); }
.file-pick-preview {
  margin: 0 0 0.85rem;
  padding: 0.75rem 0.85rem;
  border-radius: 10px;
  border: 1px solid #c7d2fe;
  background: #eef2ff;
}
.file-pick-preview[hidden] { display: none !important; }
.file-pick-name {
  font-size: 0.8125rem;
  font-weight: 600;
  color: var(--accent);
  margin: 0 0 0.5rem;
  word-break: break-word;
}
#singlePickPreview {
  display: block;
  max-width: 100%;
  max-height: 200px;
  width: auto;
  height: auto;
  margin: 0 auto;
  border-radius: 8px;
  object-fit: contain;
  background: repeating-conic-gradient(#e2e8f0 0% 25%, #fff 0% 50%) 50% / 14px 14px;
  box-shadow: 0 2px 8px rgba(15, 23, 42, 0.08);
}
#singlePickPreview[hidden] { display: none !important; }
</style>
</head>
<body data-bg-removal-ui="toos-v3">
<div class="wrap">
  <div class="card">
    <h1>Remove background</h1>
    <p class="sub">AI cutout — transparent PNG. First run may download the model (one-time).</p>
    <p class="hint">Keeps the <strong>main subject</strong> (often people + what they hold) and removes the <strong>scene behind</strong>. It does not remove people to leave only a product — use a product-only photo or edit manually for that.</p>

    <div class="tabs" role="tablist">
      <button type="button" id="tab1" role="tab" aria-selected="true" aria-controls="panel1">Single image</button>
      <button type="button" id="tab2" role="tab" aria-selected="false" aria-controls="panel2">Batch (ZIP)</button>
    </div>

    <div id="panel1" class="panel active" role="tabpanel">
      <form id="f">
        <label class="lbl" for="singleFile">Image</label>
        <label class="filebox">
          <input type="file" id="singleFile" name="image" accept="image/*" required>
          <span><strong>Choose file</strong> or drop here</span>
        </label>
        <div id="singlePickWrap" class="file-pick-preview" hidden>
          <p id="singlePickName" class="file-pick-name" aria-live="polite"></p>
          <img id="singlePickPreview" alt="Preview of selected image" hidden>
        </div>
        <label class="lbl" for="rmStrengthNum">Removal strength</label>
        <div class="control-row">
          <input type="number" id="rmStrengthNum" name="removal_strength" min="0" max="100" value="100" step="1" aria-describedby="rmStrengthHint">
          <input type="range" id="rmStrength" min="0" max="100" value="100" aria-label="Removal strength slider">
        </div>
        <p id="rmStrengthHint" class="meta"><strong><span id="rmStrengthPct">100</span>%</strong> — full cutout. Lower = blend the original photo back (softer edges / more background visible).</p>
        <button type="submit" class="btn">Remove background</button>
      </form>
      <p id="status" class="status"></p>
      <p id="err" class="err"></p>
      <div id="out"></div>
    </div>

    <div id="panel2" class="panel" role="tabpanel" hidden>
      <form id="fb">
        <label class="lbl" for="batchSize">How many images to upload this time? (max __MAX_BATCH__)</label>
        <div class="control-row">
          <input type="number" id="batchSize" min="1" max="__MAX_BATCH__" value="10" step="1" aria-describedby="batchMeta">
          <input type="range" id="batchRange" min="1" max="__MAX_BATCH__" value="10" aria-label="Batch size slider">
        </div>
        <p id="batchMeta" class="meta">You may select <strong>up to <span id="batchCap">10</span></strong> files. Server limit: <strong>__MAX_BATCH__</strong>.</p>
        <label class="lbl" for="batchFiles">Images</label>
        <label class="filebox">
          <input type="file" id="batchFiles" name="images" accept="image/*" multiple>
          <span><strong>Choose files</strong> — multiple selection</span>
        </label>
        <p id="filePickMeta" class="meta"></p>
        <label class="lbl" for="batchRmNum">Removal strength (applies to every image)</label>
        <div class="control-row">
          <input type="number" id="batchRmNum" name="removal_strength" min="0" max="100" value="100" step="1" aria-describedby="batchRmHint">
          <input type="range" id="batchRmRange" min="0" max="100" value="100" aria-label="Batch removal strength">
        </div>
        <p id="batchRmHint" class="meta">Same meaning as single mode: <strong><span id="batchRmPct">100</span>%</strong> = full removal.</p>
        <button type="submit" class="btn">Process batch &amp; download ZIP</button>
      </form>
      <p id="statusB" class="status"></p>
      <p id="errB" class="err"></p>
    </div>
  </div>
</div>
<script>
(function () {
  var MAX_BATCH = __MAX_BATCH__;
  var tab1 = document.getElementById("tab1");
  var tab2 = document.getElementById("tab2");
  var panel1 = document.getElementById("panel1");
  var panel2 = document.getElementById("panel2");
  function showPanel(which) {
    var single = which === 1;
    tab1.setAttribute("aria-selected", single);
    tab2.setAttribute("aria-selected", !single);
    panel1.classList.toggle("active", single);
    panel2.classList.toggle("active", !single);
    panel1.hidden = !single;
    panel2.hidden = single;
  }
  tab1.onclick = function () { showPanel(1); };
  tab2.onclick = function () { showPanel(2); };

  var batchSize = document.getElementById("batchSize");
  var batchRange = document.getElementById("batchRange");
  var batchCap = document.getElementById("batchCap");
  function syncBatch(n) {
    n = Math.max(1, Math.min(MAX_BATCH, parseInt(n, 10) || 1));
    batchSize.value = n;
    batchRange.value = n;
    batchCap.textContent = n;
  }
  syncBatch(batchSize.value);

  var singlePickUrl = null;
  var singleFile = document.getElementById("singleFile");
  var singlePickWrap = document.getElementById("singlePickWrap");
  var singlePickName = document.getElementById("singlePickName");
  var singlePickPreview = document.getElementById("singlePickPreview");
  function fmtBytes(n) {
    if (n < 1024) return n + " B";
    if (n < 1048576) return (n / 1024).toFixed(1) + " KB";
    return (n / 1048576).toFixed(2) + " MB";
  }
  function updateSinglePick() {
    if (singlePickUrl) {
      URL.revokeObjectURL(singlePickUrl);
      singlePickUrl = null;
    }
    var f = singleFile.files && singleFile.files[0];
    if (!f) {
      singlePickWrap.hidden = true;
      singlePickName.textContent = "";
      singlePickPreview.removeAttribute("src");
      singlePickPreview.hidden = true;
      return;
    }
    singlePickName.textContent = "Selected: " + f.name + " · " + fmtBytes(f.size);
    singlePickWrap.hidden = false;
    if (f.type && f.type.indexOf("image/") === 0) {
      singlePickUrl = URL.createObjectURL(f);
      singlePickPreview.src = singlePickUrl;
      singlePickPreview.hidden = false;
    } else {
      singlePickPreview.removeAttribute("src");
      singlePickPreview.hidden = true;
    }
  }
  singleFile.addEventListener("change", updateSinglePick);

  var rmStrength = document.getElementById("rmStrength");
  var rmStrengthNum = document.getElementById("rmStrengthNum");
  var rmStrengthPct = document.getElementById("rmStrengthPct");
  function syncRm(n) {
    n = Math.max(0, Math.min(100, parseInt(n, 10) || 0));
    rmStrength.value = n;
    rmStrengthNum.value = n;
    rmStrengthPct.textContent = n;
  }
  syncRm(rmStrengthNum.value);
  rmStrengthNum.oninput = function () { syncRm(rmStrengthNum.value); };
  rmStrength.oninput = function () { syncRm(rmStrength.value); };

  var batchRmNum = document.getElementById("batchRmNum");
  var batchRmRange = document.getElementById("batchRmRange");
  var batchRmPct = document.getElementById("batchRmPct");
  function syncBatchRm(n) {
    n = Math.max(0, Math.min(100, parseInt(n, 10) || 0));
    batchRmNum.value = n;
    batchRmRange.value = n;
    batchRmPct.textContent = n;
  }
  syncBatchRm(batchRmNum.value);
  batchRmNum.oninput = function () { syncBatchRm(batchRmNum.value); };
  batchRmRange.oninput = function () { syncBatchRm(batchRmRange.value); };

  var batchFiles = document.getElementById("batchFiles");
  var filePickMeta = document.getElementById("filePickMeta");
  function updateFileMeta() {
    var n = batchFiles.files.length;
    var cap = parseInt(batchSize.value, 10) || 1;
    if (n === 0) {
      filePickMeta.textContent = "";
      return;
    }
    if (n > cap) {
      filePickMeta.innerHTML = "<span style=\\"color:var(--danger)\\">Selected <strong>" + n + "</strong> files — exceeds your limit of <strong>" + cap + "</strong>. Remove some or raise the number above.</span>";
    } else {
      filePickMeta.innerHTML = "Ready: <strong>" + n + "</strong> file(s) (limit this run: <strong>" + cap + "</strong>).";
    }
  }
  batchFiles.onchange = updateFileMeta;
  batchSize.oninput = function () {
    syncBatch(batchSize.value);
    updateFileMeta();
  };
  batchRange.oninput = function () {
    syncBatch(batchRange.value);
    updateFileMeta();
  };

  function showErr(el, msg) {
    el.textContent = msg || "";
    el.classList.toggle("show", !!msg);
  }

  document.getElementById("f").onsubmit = async function (e) {
    e.preventDefault();
    var err = document.getElementById("err");
    var st = document.getElementById("status");
    var out = document.getElementById("out");
    showErr(err, "");
    out.innerHTML = "";
    st.textContent = "Working…";
    try {
      var r = await fetch("/remove-bg", { method: "POST", body: new FormData(e.target) });
      if (!r.ok) {
        var raw = await r.text();
        st.textContent = "";
        try { showErr(err, JSON.parse(raw).error || raw); }
        catch (ex) { showErr(err, raw || ("Error " + r.status)); }
        return;
      }
      var blob = await r.blob();
      var url = URL.createObjectURL(blob);
      out.innerHTML = "<p class=\\"sub\\" style=\\"margin-bottom:0.5rem\\">Result</p><img src=\\"" + url + "\\" alt=\\"Cutout\\"><br><a class=\\"dl\\" download=\\"nobg.png\\" href=\\"" + url + "\\">Download PNG</a>";
      st.textContent = "Done.";
    } catch (x) {
      st.textContent = "";
      showErr(err, String(x));
    }
  };

  document.getElementById("fb").onsubmit = async function (e) {
    e.preventDefault();
    var err = document.getElementById("errB");
    var st = document.getElementById("statusB");
    showErr(err, "");
    var input = document.getElementById("batchFiles");
    var cap = Math.max(1, Math.min(MAX_BATCH, parseInt(batchSize.value, 10) || 1));
    if (!input.files.length) {
      st.textContent = "";
      showErr(err, "Select at least one image.");
      return;
    }
    if (input.files.length > cap) {
      st.textContent = "";
      showErr(err, "Too many files (" + input.files.length + "). Your limit for this run is " + cap + " (max " + MAX_BATCH + " server cap). Remove files or increase \\u201cHow many images\\u201d.");
      return;
    }
    st.textContent = "Working — batch can take several minutes…";
    var fd = new FormData();
    for (var i = 0; i < input.files.length; i++) fd.append("images", input.files[i]);
    try {
      var r = await fetch("/remove-bg-batch", { method: "POST", body: fd });
      if (!r.ok) {
        var raw = await r.text();
        st.textContent = "";
        try { showErr(err, JSON.parse(raw).error || raw); }
        catch (ex) { showErr(err, raw || ("Error " + r.status)); }
        return;
      }
      var blob = await r.blob();
      var url = URL.createObjectURL(blob);
      var a = document.createElement("a");
      a.href = url;
      a.download = "nobg_batch.zip";
      a.click();
      st.textContent = "Done — ZIP downloaded (PNGs only).";
    } catch (x) {
      st.textContent = "";
      showErr(err, String(x));
    }
  };
})();
</script>
</body>
</html>
"""


def create_app() -> Flask:
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = _max_mb * 1024 * 1024

    @app.after_request
    def _mark_service(resp):
        resp.headers["X-BG-Removal-Service"] = "1"
        return resp

    _cors = _cors_origins()
    CORS(
        app,
        resources={
            r"/remove-bg": {"origins": _cors, "methods": ["POST", "OPTIONS"]},
            r"/remove-bg-batch": {"origins": _cors, "methods": ["POST", "OPTIONS"]},
        },
    )

    @app.errorhandler(413)
    def payload_too_large(_e):
        return {"error": "Upload exceeds maximum allowed size."}, 413

    @app.route("/", methods=["GET"])
    def index():
        # Browsers (Accept prefers HTML) → upload form. APIs / curl → JSON unless ?format=json forced.
        if request.args.get("format") != "json":
            preferred = request.accept_mimetypes.best_match(["application/json", "text/html"])
            if preferred == "text/html":
                return redirect("/upload", code=302)
        return {
            "service": "background_removal",
            "endpoints": {
                "/health": {"method": "GET", "description": "Liveness check"},
                "/remove-bg": {
                    "method": "POST",
                    "description": "Multipart field 'image'; optional removal_strength 0–100 (default 100). Returns image/png",
                },
                "/remove-bg-batch": {
                    "method": "POST",
                    "description": f"Multipart field 'images' (repeat per file), optional removal_strength 0–100; max {_max_batch}; returns application/zip (PNGs only)",
                },
                "/upload": {
                    "method": "GET",
                    "description": "Browser form to pick image and call /remove-bg",
                },
                "/ui": {
                    "method": "GET",
                    "description": "Same page as /upload",
                },
            },
        }, 200

    def _upload_page():
        html = _UPLOAD_HTML.replace("__MAX_BATCH__", str(_max_batch))
        if "__MAX_BATCH__" in html:
            raise RuntimeError("Internal error: __MAX_BATCH__ not fully substituted in upload HTML")
        html = html.replace(
            '<body data-bg-removal-ui="toos-v3">',
            f'<body data-bg-removal-ui="toos-v3"><!-- bg-removal-max-batch={_max_batch} -->',
            1,
        )
        return Response(
            html,
            mimetype="text/html; charset=utf-8",
            headers={
                "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
                "Pragma": "no-cache",
                "Expires": "0",
                "X-BG-Removal-UI-Version": "6",
                "X-BG-Removal-Upload-Mark": "tabs+batch",
                "X-BG-Removal-Max-Batch": str(_max_batch),
            },
        )

    # strict_slashes=False so /upload and /upload/ both work.
    app.add_url_rule(
        "/upload",
        view_func=_upload_page,
        methods=["GET"],
        strict_slashes=False,
    )
    app.add_url_rule(
        "/ui",
        view_func=_upload_page,
        methods=["GET"],
        strict_slashes=False,
    )

    @app.route("/health", methods=["GET"])
    def health():
        return {
            "status": "ok",
            "service": "background_removal",
            "max_batch": _max_batch,
        }, 200

    @app.route("/remove-bg", methods=["POST"])
    def remove_bg():
        if "image" not in request.files:
            return {"error": "Missing file field 'image'."}, 400

        upload = request.files["image"]
        if not upload or upload.filename == "":
            return {"error": "No image file selected."}, 400

        try:
            validate_mimetype(upload.mimetype)
        except ValueError as exc:
            return {"error": str(exc)}, 400

        try:
            raw = read_upload_payload(upload.stream, request.content_length)
            if not raw:
                return {"error": "Empty file."}, 400
            strength = _parse_removal_strength(request.form)
            with _infer_lock:
                png_bytes = remove_background(
                    raw, _get_rembg_session(), removal_strength_pct=strength
                )
        except ValueError as exc:
            return {"error": str(exc)}, 400
        except Exception:
            app.logger.exception("Background removal failed")
            return {"error": "Processing failed."}, 500

        return Response(
            png_bytes,
            mimetype="image/png",
            headers={
                "Content-Disposition": 'inline; filename="nobg.png"',
                "Cache-Control": "no-store",
            },
        )

    @app.route("/remove-bg-batch", methods=["POST"])
    def remove_bg_batch():
        uploads = [f for f in request.files.getlist("images") if f and f.filename]
        if not uploads:
            return {
                "error": "Missing or empty field 'images' (append one file per part, same field name).",
            }, 400
        if len(uploads) > _max_batch:
            return {"error": f"Too many files (max {_max_batch})."}, 400

        strength = _parse_removal_strength(request.form)
        manifest: dict = {"ok": [], "failed": []}
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".zip")
        tmp_path = tmp.name
        tmp.close()
        try:
            with zipfile.ZipFile(tmp_path, "w", zipfile.ZIP_DEFLATED) as zf:
                for i, upload in enumerate(uploads):
                    zip_name = f"{i + 1:03d}_{_zip_stem(upload.filename)}.png"
                    try:
                        validate_mimetype(upload.mimetype)
                        raw = read_upload_payload(upload.stream, request.content_length)
                        if not raw:
                            raise ValueError("Empty file.")
                        with _infer_lock:
                            png_bytes = remove_background(
                                raw,
                                _get_rembg_session(),
                                removal_strength_pct=strength,
                            )
                        zf.writestr(zip_name, png_bytes)
                        manifest["ok"].append(zip_name)
                    except ValueError as exc:
                        manifest["failed"].append(
                            {"file": upload.filename, "error": str(exc)}
                        )
                    except Exception:
                        app.logger.exception("Batch item failed: %s", upload.filename)
                        manifest["failed"].append(
                            {"file": upload.filename, "error": "Processing failed."}
                        )

            if not manifest["ok"]:
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass
                return {
                    "error": "All images failed.",
                    "failed": manifest["failed"],
                }, 400

            @after_this_request
            def _unlink_zip(response):
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass
                return response

            return send_file(
                tmp_path,
                mimetype="application/zip",
                as_attachment=True,
                download_name="nobg_batch.zip",
                max_age=0,
            )
        except Exception:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
            raise

    return app


app = create_app()


def _can_bind_port(host: str, port: int) -> bool:
    bind = "0.0.0.0" if host == "0.0.0.0" else host
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        sock.bind((bind, port))
        return True
    except OSError as exc:
        if exc.errno not in (errno.EADDRINUSE, errno.EACCES):
            raise
        return False
    finally:
        sock.close()


if __name__ == "__main__":
    host = os.environ.get("BG_REMOVAL_HOST", "127.0.0.1")
    port_env_set = "BG_REMOVAL_PORT" in os.environ
    port = int(os.environ.get("BG_REMOVAL_PORT", "5050"))

    print("Loaded app from:", os.path.abspath(__file__))
    print("Routes:", ", ".join(sorted({r.rule for r in app.url_map.iter_rules()})))
    _batch_src = (
        f"env BG_REMOVAL_MAX_BATCH={os.environ['BG_REMOVAL_MAX_BATCH']!r}"
        if "BG_REMOVAL_MAX_BATCH" in os.environ
        else f"default {_DEFAULT_MAX_BATCH}"
    )
    print(f"Max images per batch (UI + /remove-bg-batch): {_max_batch} ({_batch_src})")
    if "Batch (ZIP)" not in _UPLOAD_HTML:
        raise SystemExit("Internal error: upload HTML missing Batch tab label.")

    if not _can_bind_port(host, port):
        if port_env_set:
            alt = port + 1 if port < 65535 else port - 1
            print()
            print(f"Port {port} is already in use (BG_REMOVAL_PORT is set).")
            print("  • Free it:  lsof -i :" + str(port) + "  then  kill <pid>")
            print(f"  • Or pick another:  BG_REMOVAL_PORT={alt} python3 run_bg_removal.py")
            print("  (On macOS, lsof may label 5050 as ita-agent — same thing.)")
            print()
            raise SystemExit(1)
        for candidate in range(5050, 5070):
            if _can_bind_port(host, candidate):
                print()
                print(f"Port 5050 is in use → using {candidate} instead.")
                print(f"  Free 5050 later:  lsof -i :5050  then  kill <pid>")
                print()
                print("  Use the URL printed below — :5050 is a different program, not this service.")
                print()
                port = candidate
                break
        else:
            print()
            print("Ports 5050–5069 are all in use. Free one (lsof -i :5050) or set BG_REMOVAL_PORT.")
            print()
            raise SystemExit(1)

    base = f"http://{host}:{port}" if host != "0.0.0.0" else f"http://127.0.0.1:{port}"
    print(f"Listening on {base}")
    print(f"Upload page: {base}/upload  (or {base}/ui)")
    print("If /upload 404s, another process may own that port — run: lsof -i :" + str(port))
    print()
    print("Check you see the *this* app in the browser:")
    print(
        f"  curl -sS '{base}/upload' | grep -F -e 'Batch (ZIP)' -e 'data-bg-removal-ui' "
        "&& echo '  → OK (this repo)' || echo '  → Not this server (wrong URL/port)'"
    )
    print(f"  curl -sSI '{base}/upload' | grep -i X-BG-Removal-UI-Version")
    print()
    # Reloader only safe when the process was started as `python3 run_bg_removal.py` (repo root).
    # Running `python3 services/background_removal/app.py` + reloader → child: No module named app.
    _want_reload = os.environ.get("BG_REMOVAL_RELOAD", "").lower() in ("1", "true", "yes")
    _entry = os.path.basename(os.path.abspath(sys.argv[0])).lower()
    _reload_ok = _entry == "run_bg_removal.py"
    if _want_reload and not _reload_ok:
        print(
            "BG_REMOVAL_RELOAD ignored — start from repo root:  python3 run_bg_removal.py",
            file=sys.stderr,
        )
    _reload = _want_reload and _reload_ok
    app.run(host=host, port=port, threaded=True, use_reloader=_reload)
