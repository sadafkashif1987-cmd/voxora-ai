import json, os, shutil, subprocess, threading, time, uuid
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from .engine import synthesize
from .text_splitter import split_text

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
JOBS = DATA / "jobs"
VOICES = DATA / "voices"
JOBS.mkdir(parents=True, exist_ok=True)
VOICES.mkdir(parents=True, exist_ok=True)

_executor = ThreadPoolExecutor(max_workers=1)
_controls = {}
_lock = threading.Lock()
_active_workers = set()

def _job_dir(job_id): return JOBS / job_id
def _meta_path(job_id): return _job_dir(job_id) / "job.json"

def _read(job_id):
    p = _meta_path(job_id)
    if not p.exists(): return None
    return json.loads(p.read_text(encoding="utf-8"))

def _write(meta):
    p = _meta_path(meta["id"])
    p.parent.mkdir(parents=True, exist_ok=True)
    # Atomic replace prevents the UI polling endpoint from reading a half-written JSON file.
    tmp = p.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, p)

def create_job(text, language, voice_id, consent):
    job_id = uuid.uuid4().hex[:12]
    chunks = split_text(text)
    folder = _job_dir(job_id)
    folder.mkdir(parents=True, exist_ok=True)
    meta = {
        "id": job_id, "text": text, "language": language, "voice_id": voice_id,
        "consent": bool(consent), "status": "queued", "total": len(chunks),
        "completed": 0, "created": time.time(), "updated": time.time(),
        "error": None, "chunks": chunks, "eta_seconds": None
    }
    _write(meta)
    _controls[job_id] = {"pause": threading.Event(), "cancel": threading.Event()}
    _executor.submit(_run_worker, job_id)
    return public_job(meta)

def public_job(meta):
    if not meta: return None
    elapsed = max(0.0, time.time() - meta.get("created", time.time()))
    return {k: meta.get(k) for k in ("id","language","status","total","completed","error","eta_seconds","created","updated")} | {"progress": round(100 * meta["completed"] / max(1, meta["total"]), 1)}

def _run_worker(job_id):
    # Prevent duplicate workers when Resume is clicked while a paused worker is still waiting.
    with _lock:
        if job_id in _active_workers:
            return
        _active_workers.add(job_id)
    try:
        _worker(job_id)
    finally:
        with _lock:
            _active_workers.discard(job_id)

def _worker(job_id):
    meta = _read(job_id)
    if not meta: return
    control = _controls.setdefault(job_id, {"pause": threading.Event(), "cancel": threading.Event()})
    meta["status"] = "running"; _write(meta)
    folder = _job_dir(job_id)
    voice_path = VOICES / meta["voice_id"]
    durations = []
    try:
        for index, chunk in enumerate(meta["chunks"]):
            if control["cancel"].is_set():
                meta["status"] = "cancelled"; _write(meta); return
            while control["pause"].is_set():
                if control["cancel"].is_set():
                    meta["status"] = "cancelled"; _write(meta); return
                meta["status"] = "paused"; _write(meta); time.sleep(0.4)
            chunk_path = folder / f"chunk_{index:05d}.wav"
            if not chunk_path.exists():
                started = time.time()
                synthesize(chunk, meta["language"], str(voice_path), str(chunk_path))
                durations.append(time.time() - started)
            meta["completed"] = index + 1
            meta["updated"] = time.time()
            remaining = meta["total"] - meta["completed"]
            meta["eta_seconds"] = int((sum(durations)/len(durations))*remaining) if durations else None
            meta["status"] = "running"
            _write(meta)
        # Join saved WAV chunks, then encode to MP3. Keep WAV chunks for resumability.
        concat_file = folder / "concat.txt"
        with concat_file.open("w", encoding="utf-8") as f:
            for i in range(meta["total"]):
                f.write(f"file '{(folder / f'chunk_{i:05d}.wav').as_posix()}'\n")
        output = folder / "output.mp3"
        subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file), "-codec:a", "libmp3lame", "-q:a", "3", str(output)], check=True, capture_output=True)
        meta["status"] = "completed"; meta["eta_seconds"] = 0; meta["updated"] = time.time(); _write(meta)
    except Exception as exc:
        meta["status"] = "error"; meta["error"] = str(exc); meta["updated"] = time.time(); _write(meta)


def recover_interrupted_jobs():
    # After a server restart, previously active jobs are safely offered as resumable.
    for meta_file in JOBS.glob("*/job.json"):
        try:
            meta = json.loads(meta_file.read_text(encoding="utf-8"))
            if meta.get("status") in ("running", "queued"):
                meta["status"] = "paused"
                meta["updated"] = time.time()
                meta_file.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            continue

def get_job(job_id):
    return public_job(_read(job_id))

def list_jobs():
    out = []
    for p in JOBS.glob("*/job.json"):
        m = json.loads(p.read_text(encoding="utf-8"))
        out.append(public_job(m))
    return sorted(out, key=lambda x: x["created"], reverse=True)

def pause_job(job_id):
    c = _controls.setdefault(job_id, {"pause": threading.Event(), "cancel": threading.Event()})
    c["pause"].set()
    m = _read(job_id)
    if m and m["status"] in ("queued","running"): m["status"]="paused"; _write(m)
    return get_job(job_id)

def resume_job(job_id):
    m = _read(job_id)
    if not m: return None
    c = _controls.setdefault(job_id, {"pause": threading.Event(), "cancel": threading.Event()})
    c["pause"].clear()
    c["cancel"].clear()
    with _lock:
        already_running = job_id in _active_workers
    if not already_running and m["status"] in ("paused","error","queued","running"):
        _executor.submit(_run_worker, job_id)
    return get_job(job_id)

def cancel_job(job_id):
    c = _controls.setdefault(job_id, {"pause": threading.Event(), "cancel": threading.Event()})
    c["cancel"].set(); c["pause"].clear()
    m = _read(job_id)
    if m: m["status"]="cancelled"; _write(m)
    return get_job(job_id)

def delete_job(job_id):
    shutil.rmtree(_job_dir(job_id), ignore_errors=True)
    return True

def save_voice(filename, content):
    ext = Path(filename).suffix.lower()
    if ext not in (".wav", ".mp3", ".m4a", ".ogg", ".flac", ".webm"):
        raise ValueError("Unsupported audio format. Use WAV, MP3, M4A, OGG, FLAC or WebM.")
    token = uuid.uuid4().hex
    raw_path = VOICES / (token + ext)
    voice_id = token + "_normalized.wav"
    wav_path = VOICES / voice_id
    raw_path.write_bytes(content)
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(raw_path), "-ac", "1", "-ar", "24000", str(wav_path)],
            check=True, capture_output=True
        )
    except FileNotFoundError:
        raw_path.unlink(missing_ok=True)
        raise ValueError("FFmpeg is required to prepare uploaded audio. Install FFmpeg and restart Voxora.")
    except subprocess.CalledProcessError as exc:
        raw_path.unlink(missing_ok=True)
        wav_path.unlink(missing_ok=True)
        raise ValueError("Could not read this audio file. Try a clear WAV or MP3 recording.")
    raw_path.unlink(missing_ok=True)
    return voice_id

def delete_voice(voice_id):
    p = VOICES / Path(voice_id).name
    if p.exists(): p.unlink()
    return True

def voice_list():
    return [{"id":p.name, "name":p.name[:8]} for p in VOICES.iterdir() if p.is_file()]
