# Deployment Guide — Pencil Sketch Video Studio

Step-by-step one-click deploy to **Render**.

## What you need

- A free [GitHub](https://github.com) account
- A free [Render](https://render.com) account
- ~10 minutes

> No API keys. No secrets. No paid services. Everything is open source.

---

## Step 1 — Get the code on GitHub

Unzip `pencil-sketch-studio.zip`, then:

```bash
cd pencil-sketch-studio
git init
git add .
git commit -m "Initial commit"
```

Create a new empty repo on github.com (e.g. `pencil-sketch-studio`), then:

```bash
git remote add origin https://github.com/<your-username>/pencil-sketch-studio.git
git branch -M main
git push -u origin main
```

---

## Step 2 — Deploy on Render

1. Go to **https://dashboard.render.com**
2. Click **`New +` → `Blueprint`**
3. Connect your GitHub account if prompted
4. Pick the **`pencil-sketch-studio`** repo
5. Render reads `render.yaml` automatically — click **Apply**
6. Wait ~5–8 minutes for the first Docker build

When the status badge turns green, open the generated URL like
`https://pencil-sketch-studio.onrender.com`.

Hit `/healthz` to verify the server is alive:
```
{"status":"ok","time":"..."}
```

---

## Step 3 — Environment variables

The blueprint sets these automatically. To override, go to
**Render dashboard → your service → Environment**:

| Variable             | Default | Description                                       |
| -------------------- | ------- | ------------------------------------------------- |
| `MAX_UPLOAD_MB`      | 512     | Max upload size in megabytes                      |
| `FFMPEG_TIMEOUT_SEC` | 3600    | FFmpeg mux timeout                                |
| `CLEANUP_HOURS`      | 2       | Auto-delete uploads/outputs older than X hours    |
| `PYTHONUNBUFFERED`   | 1       | Stream logs in real time                          |
| `PORT`               | auto    | Render sets this — do not change                  |

After saving, Render restarts your service automatically.

---

## Step 4 — Plan sizing

| Plan       | RAM     | Good for                                    |
| ---------- | ------- | ------------------------------------------- |
| Free       | 512 MB  | tiny clips (< 30 s, 480p) — will timeout    |
| **Starter**| 512 MB  | recommended default — short HD clips        |
| Standard   | 2 GB    | 5–10 min HD videos                          |
| Pro        | 4 GB+   | 10+ min 1080p / 4K                          |

The blueprint defaults to **Starter**. Change `plan:` in `render.yaml` and push — Render redeploys automatically.

> Free plan also spins down after 15 min of inactivity. First request after sleep takes ~30s to wake.

---

## Step 5 — Custom domain (optional)

Render dashboard → your service → **Settings → Custom Domains → Add**.
Add a CNAME at your DNS provider pointing to the Render URL — SSL is automatic.

---

## Troubleshooting

| Symptom                        | Fix                                                                 |
| ------------------------------ | ------------------------------------------------------------------- |
| Build fails on `opencv` import | Make sure you're using `opencv-python-headless`, not `opencv-python` |
| 413 error on upload            | Raise `MAX_UPLOAD_MB`                                               |
| Out of memory mid-render       | Upgrade plan, or process shorter clips                              |
| Request times out at 100s      | You're on Free plan. Upgrade to Starter+                            |
| Audio missing from output      | Source had no audio track — that's expected                         |

---

## Local test before deploying

```bash
docker build -t pencil-sketch .
docker run -p 10000:10000 pencil-sketch
# open http://localhost:10000
```

You're done. 🎉
