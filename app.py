"""
Pencil Sketch Video Studio
--------------------------
A production-ready Flask app that converts uploaded videos into
pencil-sketch style videos with optional color matching.

Features:
  - Upload video (mp4, mov, avi, mkv, webm)
  - Convert to pencil sketch (B&W or color-matched)
  - Adjustable intensity & blend
  - Live progress tracking
  - Original-vs-sketch timeline preview
  - Download processed result
  - Auto-cleanup of old files

Stack: Flask + OpenCV + FFmpeg (all free / open source)
"""

import os
import uuid
import time
import threading
import subprocess
from pathlib import Path
from datetime import datetime, timedelta

import cv2
import numpy as np
from flask import (
    Flask, render_template, request, jsonify,
    send_from_directory, url_for, abort
)
from werkzeug.utils import secure_filename

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).parent.resolve()
UPLOAD_DIR = BASE_DIR / "uploads"
OUTPUT_DIR = BASE_DIR / "outputs"
UPLOAD_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

ALLOWED_EXT = {"mp4", "mov", "avi", "mkv", "webm", "m4v"}
MAX_UPLOAD_MB = int(os.environ.get("MAX_UPLOAD_MB", "512"))
FFMPEG_TIMEOUT = int(os.environ.get("FFMPEG_TIMEOUT_SEC", "3600"))
CLEANUP_HOURS = int(os.environ.get("CLEANUP_HOURS", "2"))

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_MB * 1024 * 1024
app.config["UPLOAD_DIR"] = str(UPLOAD_DIR)
app.config["OUTPUT_DIR"] = str(OUTPUT_DIR)

# In-memory job registry (single-instance; fine for Render free/starter)
JOBS = {}
JOBS_LOCK = threading.Lock()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def allowed_file(name: str) -> bool:
    return "." in name and name.rsplit(".", 1)[1].lower() in ALLOWED_EXT


def make_pencil_frame(frame: np.ndarray, intensity: int = 21,
                      color_blend: float = 0.0) -> np.ndarray:
    """
    Convert a single BGR frame to a pencil-sketch frame.

    intensity   : odd Gaussian blur kernel size (higher = softer strokes)
    color_blend : 0.0 = pure pencil (B&W), 1.0 = full color overlay
    """
    if intensity % 2 == 0:
        intensity += 1
    intensity = max(3, min(51, intensity))

    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    inv = 255 - gray
    blur = cv2.GaussianBlur(inv, (intensity, intensity), 0)
    inv_blur = 255 - blur
    sketch = cv2.divide(gray, inv_blur, scale=256.0)
    sketch_bgr = cv2.cvtColor(sketch, cv2.COLOR_GRAY2BGR)

    if color_blend <= 0.01:
        return sketch_bgr

    # Color-matched: blend the sketch luminance with the original color.
    color_blend = max(0.0, min(1.0, color_blend))
    blended = cv2.addWeighted(sketch_bgr, 1.0 - color_blend,
                              frame, color_blend, 0)
    return blended


def probe_video(path: Path) -> dict:
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise RuntimeError("Could not open video")
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    cap.release()
    return {"fps": fps, "frames": frames, "width": w, "height": h,
            "duration": frames / fps if fps else 0}


def mux_audio(silent_video: Path, original: Path, final: Path):
    """Copy the original audio track onto the processed video (no re-encode)."""
    cmd = [
        "ffmpeg", "-y",
        "-i", str(silent_video),
        "-i", str(original),
        "-c:v", "copy", "-c:a", "aac",
        "-map", "0:v:0", "-map", "1:a:0?",
        "-shortest",
        str(final),
    ]
    try:
        subprocess.run(cmd, check=True, timeout=FFMPEG_TIMEOUT,
                       capture_output=True)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
        # No audio or ffmpeg failed -> just keep the silent video.
        silent_video.replace(final)


def process_video_job(job_id: str, src: Path, dst: Path,
                      intensity: int, color_blend: float):
    """Background worker: read frames, sketch them, write output."""
    try:
        info = probe_video(src)
        with JOBS_LOCK:
            JOBS[job_id]["meta"] = info

        cap = cv2.VideoCapture(str(src))
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        tmp_silent = dst.with_suffix(".silent.mp4")
        writer = cv2.VideoWriter(str(tmp_silent), fourcc, info["fps"],
                                 (info["width"], info["height"]))

        total = info["frames"] or 1
        done = 0
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            out = make_pencil_frame(frame, intensity=intensity,
                                    color_blend=color_blend)
            writer.write(out)
            done += 1
            if done % 15 == 0:
                with JOBS_LOCK:
                    JOBS[job_id]["progress"] = round(done / total * 100, 1)

        cap.release()
        writer.release()

        with JOBS_LOCK:
            JOBS[job_id]["progress"] = 99.0
            JOBS[job_id]["status"] = "muxing"

        mux_audio(tmp_silent, src, dst)
        if tmp_silent.exists():
            tmp_silent.unlink(missing_ok=True)

        with JOBS_LOCK:
            JOBS[job_id].update({
                "status": "done",
                "progress": 100.0,
                "output": dst.name,
                "finished_at": time.time(),
            })
    except Exception as exc:  # noqa: BLE001
        with JOBS_LOCK:
            JOBS[job_id].update({"status": "error", "error": str(exc)})


def cleanup_old_files():
    cutoff = datetime.now() - timedelta(hours=CLEANUP_HOURS)
    for d in (UPLOAD_DIR, OUTPUT_DIR):
        for f in d.glob("*"):
            try:
                if datetime.fromtimestamp(f.stat().st_mtime) < cutoff:
                    f.unlink()
            except OSError:
                pass


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    return render_template("index.html",
                           max_mb=MAX_UPLOAD_MB,
                           allowed=sorted(ALLOWED_EXT))


@app.route("/healthz")
def healthz():
    return {"status": "ok", "time": datetime.utcnow().isoformat()}, 200


@app.route("/upload", methods=["POST"])
def upload():
    cleanup_old_files()

    if "video" not in request.files:
        return jsonify({"error": "No file provided"}), 400
    f = request.files["video"]
    if not f.filename or not allowed_file(f.filename):
        return jsonify({"error": "Unsupported file type"}), 400

    intensity = int(request.form.get("intensity", 21))
    color_blend = float(request.form.get("color_blend", 0.0))

    job_id = uuid.uuid4().hex[:12]
    safe = secure_filename(f.filename)
    src = UPLOAD_DIR / f"{job_id}_{safe}"
    dst = OUTPUT_DIR / f"sketch_{job_id}.mp4"
    f.save(src)

    with JOBS_LOCK:
        JOBS[job_id] = {
            "status": "processing",
            "progress": 0.0,
            "source": src.name,
            "created_at": time.time(),
        }

    t = threading.Thread(target=process_video_job,
                         args=(job_id, src, dst, intensity, color_blend),
                         daemon=True)
    t.start()

    return jsonify({"job_id": job_id})


@app.route("/status/<job_id>")
def status(job_id):
    with JOBS_LOCK:
        job = JOBS.get(job_id)
    if not job:
        return jsonify({"error": "Unknown job"}), 404
    resp = dict(job)
    if job.get("status") == "done":
        resp["download_url"] = url_for("download", filename=job["output"])
        resp["preview_url"] = url_for("download", filename=job["output"])
    return jsonify(resp)


@app.route("/download/<filename>")
def download(filename):
    safe = secure_filename(filename)
    path = OUTPUT_DIR / safe
    if not path.exists():
        abort(404)
    return send_from_directory(str(OUTPUT_DIR), safe, as_attachment=False)


@app.errorhandler(413)
def too_large(_):
    return jsonify({"error": f"File exceeds {MAX_UPLOAD_MB} MB limit"}), 413


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=False)
