# Lightweight Docker image for Render FREE tier (FastAPI + FFmpeg + Edge TTS)
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    STORAGE_DIR=/tmp/ai_studio_data

# Install FFmpeg (for MP4 exports + style reference clips) and DejaVu fonts for crisp text rendering
RUN apt-get update && \
    apt-get install -y --no-install-recommends ffmpeg fonts-dejavu-core && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements-render.txt ./
RUN pip install --no-cache-dir -r requirements-render.txt

COPY app ./app

# Render injects $PORT at runtime (defaults to 8000 locally)
EXPOSE 8000
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
