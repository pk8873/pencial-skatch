# Pencil Sketch Video Studio

Convert any video into a pencil-sketch animation. 100% free and open source — built with **Flask + OpenCV + FFmpeg**.

![demo](https://img.shields.io/badge/stack-Flask%20%7C%20OpenCV%20%7C%20FFmpeg-blue)

## Features

- Upload video (MP4, MOV, AVI, MKV, WebM, M4V — up to 512 MB)
- Convert frames to pencil sketch (classic inverted Gaussian dodge)
- Adjustable **stroke softness** and **color-match blend** (0% = pure pencil, 100% = colored pencil)
- Live progress bar
- Side-by-side **timeline preview** (original vs sketch, synced scrubbing)
- Audio is preserved (muxed back with FFmpeg)
- Auto-cleanup of old uploads
- Health-check endpoint at `/healthz`
- One-click deploy to **Render** via `render.yaml`

## Local development

```bash
# 1. install ffmpeg (macOS: brew install ffmpeg / Ubuntu: apt install ffmpeg)
# 2. python deps
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 3. (optional) copy env
cp .env.example .env

# 4. run
python app.py
# open http://localhost:5000
```

## Environment variables

| Variable             | Default | Purpose                                                 |
| -------------------- | ------- | ------------------------------------------------------- |
| `PORT`               | 5000    | Server port (Render sets this automatically)            |
| `MAX_UPLOAD_MB`      | 512     | Max upload size                                         |
| `FFMPEG_TIMEOUT_SEC` | 3600    | FFmpeg audio-mux timeout                                |
| `CLEANUP_HOURS`      | 2       | Delete uploads/outputs older than this many hours       |
| `PYTHONUNBUFFERED`   | 1       | Stream logs immediately                                 |

**No paid APIs, no API keys, nothing to register.**

## Deploy to Render (one-click)

1. **Push to GitHub**
   ```bash
   git init && git add . && git commit -m "init"
   gh repo create pencil-sketch-studio --public --source=. --push
   # or create the repo on github.com and push manually
   ```

2. **Render dashboard** → `New +` → `Blueprint` → connect your GitHub repo → pick `pencil-sketch-studio` → **Apply**.
   Render reads `render.yaml`, builds the Docker image, and deploys.

3. Wait ~5–8 min for the first build. When it's green, open the generated URL.
   Verify `/healthz` returns `{"status":"ok"}`.

### Plan choice

The blueprint uses **Starter** (`plan: starter`, ~$7/mo) because video processing needs more than the free plan's 512 MB RAM and 100s request limit. To try it free, change `plan: starter` → `plan: free` in `render.yaml` and remove the `disk:` key — but expect timeouts on anything longer than ~30s of video.

### Long videos (10+ minutes)

For 10-minute 1080p inputs upgrade to **Standard** or higher and increase `MAX_UPLOAD_MB`. The Docker `CMD` already uses `--timeout 0` so gunicorn won't kill long jobs.

## Tech

- **Flask** — web framework
- **OpenCV (headless)** — frame-by-frame pencil-sketch math
- **FFmpeg** — audio extraction & mux
- **Gunicorn** — production WSGI server
- **Vanilla JS** frontend — no framework, no build step

## License

MIT — do whatever you want.
