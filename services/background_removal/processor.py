"""Image preparation and rembg processing."""

from __future__ import annotations

import io
import os
import tempfile
from typing import BinaryIO

from PIL import Image, UnidentifiedImageError

# Limit longest edge before AI pass — reduces memory and latency for huge photos.
_MAX_LONG_SIDE = int(os.environ.get("BG_REMOVAL_MAX_LONG_SIDE", "2048"))

# Above this many bytes, stage upload on disk to avoid holding two huge buffers in RAM.
_TEMP_FILE_THRESHOLD_BYTES = int(
    os.environ.get("BG_REMOVAL_TEMP_THRESHOLD_BYTES", str(8 * 1024 * 1024))
)

_ALLOWED_PREFIXES = ("image/",)


def read_upload_payload(stream: BinaryIO, content_length: int | None) -> bytes:
    """Read upload into memory or a temp file, then return full bytes (temp cleaned up)."""
    if content_length is not None and content_length > _TEMP_FILE_THRESHOLD_BYTES:
        tmp = tempfile.NamedTemporaryFile(delete=False)
        tmp_path = tmp.name
        try:
            tmp.close()
            with open(tmp_path, "wb") as out:
                chunk = stream.read(1024 * 1024)
                while chunk:
                    out.write(chunk)
                    chunk = stream.read(1024 * 1024)
            with open(tmp_path, "rb") as inp:
                return inp.read()
        finally:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
    return stream.read()


def _prepare_for_rembg(image_bytes: bytes) -> bytes:
    """Open image, validate, downscale if needed; return PNG bytes for rembg."""
    try:
        img = Image.open(io.BytesIO(image_bytes))
        img.load()
    except (UnidentifiedImageError, OSError) as exc:
        raise ValueError("Invalid or unreadable image file.") from exc

    if img.mode not in ("RGB", "RGBA", "P", "L"):
        img = img.convert("RGB")
    elif img.mode == "RGBA":
        pass
    elif img.mode == "P":
        img = img.convert("RGBA")
    elif img.mode == "L":
        img = img.convert("RGB")

    w, h = img.size
    long_side = max(w, h)
    if long_side > _MAX_LONG_SIDE:
        scale = _MAX_LONG_SIDE / long_side
        new_size = (max(1, int(w * scale)), max(1, int(h * scale)))
        resample = getattr(Image, "Resampling", Image).LANCZOS
        img = img.resize(new_size, resample)

    buf = io.BytesIO()
    # PNG preserves palette/RGBA paths cleanly for rembg input.
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def validate_mimetype(mimetype: str | None) -> None:
    if not mimetype:
        raise ValueError("Missing content type for uploaded file.")
    lower = mimetype.lower()
    if not any(lower.startswith(p) for p in _ALLOWED_PREFIXES):
        raise ValueError("File must be an image (image/*).")


def _apply_removal_strength(cutout_png: bytes, prepared_png: bytes, strength_pct: int) -> bytes:
    """Blend cutout over the prepared original; strength scales the cutout alpha (0–100)."""
    resample = getattr(Image, "Resampling", Image).LANCZOS
    orig = Image.open(io.BytesIO(prepared_png)).convert("RGBA")
    cut = Image.open(io.BytesIO(cutout_png)).convert("RGBA")
    if cut.size != orig.size:
        cut = cut.resize(orig.size, resample)
    r, g, b, a = cut.split()
    factor = max(0.0, min(1.0, strength_pct / 100.0))
    a_scaled = a.point(lambda p, f=factor: min(255, int(round(p * f))))
    cut_scaled = Image.merge("RGBA", (r, g, b, a_scaled))
    result = Image.alpha_composite(orig, cut_scaled)
    buf = io.BytesIO()
    result.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def remove_background(image_bytes: bytes, session, removal_strength_pct: int = 100) -> bytes:
    from rembg import remove

    prepared = _prepare_for_rembg(image_bytes)
    pct = max(0, min(100, int(removal_strength_pct)))

    if pct <= 0:
        return prepared

    cutout = remove(prepared, session=session)
    if pct >= 100:
        return cutout
    return _apply_removal_strength(cutout, prepared, pct)
