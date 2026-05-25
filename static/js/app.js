const $ = (s) => document.querySelector(s);
const fileInput = $("#file");
const drop = $("#drop");
const fileName = $("#file-name");
const goBtn = $("#go");
const intensity = $("#intensity");
const blend = $("#color_blend");
const intensityVal = $("#intensity-val");
const blendVal = $("#blend-val");
const progressCard = $("#progress-card");
const resultCard = $("#result-card");
const barFill = $("#bar-fill");
const progressText = $("#progress-text");
const origVideo = $("#orig-video");
const sketchVideo = $("#sketch-video");
const downloadLink = $("#download");
const meta = $("#meta");

let currentFile = null;

intensity.addEventListener("input", () => intensityVal.textContent = intensity.value);
blend.addEventListener("input", () => blendVal.textContent = Math.round(blend.value*100)+"%");

drop.addEventListener("click", () => fileInput.click());
["dragover","dragenter"].forEach(e => drop.addEventListener(e, ev => {
  ev.preventDefault(); drop.classList.add("drag");
}));
["dragleave","drop"].forEach(e => drop.addEventListener(e, ev => {
  ev.preventDefault(); drop.classList.remove("drag");
}));
drop.addEventListener("drop", ev => {
  if (ev.dataTransfer.files[0]) { fileInput.files = ev.dataTransfer.files; handleFile(); }
});
fileInput.addEventListener("change", handleFile);

function handleFile() {
  const f = fileInput.files[0];
  if (!f) return;
  currentFile = f;
  fileName.textContent = `${f.name} · ${(f.size/1024/1024).toFixed(1)} MB`;
  goBtn.disabled = false;
  origVideo.src = URL.createObjectURL(f);
}

$("#upload-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  if (!currentFile) return;
  goBtn.disabled = true;
  resultCard.classList.add("hidden");
  progressCard.classList.remove("hidden");
  barFill.style.width = "0%";
  progressText.textContent = "Uploading…";

  const fd = new FormData();
  fd.append("video", currentFile);
  fd.append("intensity", intensity.value);
  fd.append("color_blend", blend.value);

  const r = await fetch("/upload", { method: "POST", body: fd });
  if (!r.ok) {
    const err = await r.json().catch(() => ({error:"Upload failed"}));
    progressText.textContent = err.error;
    goBtn.disabled = false;
    return;
  }
  const { job_id } = await r.json();
  poll(job_id);
});

async function poll(jobId) {
  const r = await fetch(`/status/${jobId}`);
  const j = await r.json();
  if (j.status === "error") {
    progressText.textContent = "Error: " + j.error;
    goBtn.disabled = false;
    return;
  }
  const p = j.progress || 0;
  barFill.style.width = p + "%";
  progressText.textContent = j.status === "muxing"
    ? "Adding audio…"
    : `Rendering frames… ${p.toFixed(1)}%`;

  if (j.status === "done") {
    progressCard.classList.add("hidden");
    resultCard.classList.remove("hidden");
    sketchVideo.src = j.preview_url;
    downloadLink.href = j.download_url;
    downloadLink.setAttribute("download", "pencil-sketch.mp4");
    if (j.meta) {
      const m = j.meta;
      meta.textContent = `${m.width}×${m.height} · ${m.fps.toFixed(1)} fps · ${m.duration.toFixed(1)}s · ${m.frames} frames`;
    }
    goBtn.disabled = false;
    syncTimelines();
    return;
  }
  setTimeout(() => poll(jobId), 1200);
}

// Timeline sync: scrubbing one video scrubs the other.
function syncTimelines() {
  let lock = false;
  const sync = (a, b) => a.addEventListener("seeked", () => {
    if (lock) return; lock = true; b.currentTime = a.currentTime;
    setTimeout(() => lock = false, 50);
  });
  sync(origVideo, sketchVideo);
  sync(sketchVideo, origVideo);
}
