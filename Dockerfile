# Background removal API — build from repo root: docker build -t bg-removal .
FROM python:3.11-slim-bookworm

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY wsgi.py run_bg_removal.py ./
COPY services ./services/

ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app

# One worker: rembg/ONNX loads a large model per process; multiple workers = multiple copies in RAM.
# Threads allow some concurrency for health/uploads while one inference runs.
EXPOSE 8080
CMD ["gunicorn", "--bind", "0.0.0.0:8080", "--workers", "1", "--worker-class", "gthread", "--threads", "4", "--timeout", "300", "--access-logfile", "-", "wsgi:app"]
