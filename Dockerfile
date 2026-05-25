FROM python:3.11-slim

# System deps: ffmpeg for audio mux + libs OpenCV-headless needs
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg libglib2.0-0 libsm6 libxext6 libxrender1 \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

ENV PYTHONUNBUFFERED=1 \
    PORT=10000 \
    MAX_UPLOAD_MB=512 \
    FFMPEG_TIMEOUT_SEC=3600

EXPOSE 10000

# Long timeout + single worker (video processing is CPU-bound, keep memory low)
CMD ["sh", "-c", "gunicorn app:app --bind 0.0.0.0:${PORT} --workers 1 --threads 4 --timeout 0"]
