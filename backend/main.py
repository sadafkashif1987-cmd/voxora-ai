from pathlib import Path
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from . import jobs

ROOT = Path(__file__).resolve().parents[1]
app = FastAPI(title="Voxora AI", version="1.0.0")

@app.on_event("startup")
def recover_jobs_after_restart():
    jobs.recover_interrupted_jobs()

class JobRequest(BaseModel):
    text: str
    language: str
    voice_id: str
    consent: bool

@app.get("/api/health")
def health():
    return {"ok": True, "mock_mode": __import__("os").getenv("VOXORA_MOCK","0") == "1"}

@app.post("/api/voices")
async def upload_voice(file: UploadFile = File(...)):
    content = await file.read()
    if len(content) > 50 * 1024 * 1024:
        raise HTTPException(413, "Audio file must be 50 MB or smaller.")
    try:
        voice_id = jobs.save_voice(file.filename or "voice.wav", content)
        return {"id": voice_id}
    except ValueError as e:
        raise HTTPException(400, str(e))

@app.get("/api/voices")
def list_voices():
    return jobs.voice_list()

@app.delete("/api/voices/{voice_id}")
def remove_voice(voice_id: str):
    jobs.delete_voice(voice_id)
    return {"deleted": True}

@app.post("/api/jobs")
def create_job(req: JobRequest):
    if not req.consent:
        raise HTTPException(400, "Please confirm that this is your voice or you have permission.")
    if req.language not in ("en", "hi"):
        raise HTTPException(400, "Choose English or Hindi.")
    if len(req.text.strip()) < 1:
        raise HTTPException(400, "Enter text to generate.")
    if req.voice_id not in {v["id"] for v in jobs.voice_list()}:
        raise HTTPException(400, "Upload a valid voice sample first.")
    return jobs.create_job(req.text, req.language, req.voice_id, req.consent)

@app.get("/api/jobs")
def list_jobs():
    return jobs.list_jobs()

@app.get("/api/jobs/{job_id}")
def get_job(job_id: str):
    job = jobs.get_job(job_id)
    if not job: raise HTTPException(404, "Job not found.")
    return job

@app.post("/api/jobs/{job_id}/pause")
def pause_job(job_id: str):
    return jobs.pause_job(job_id)

@app.post("/api/jobs/{job_id}/resume")
def resume_job(job_id: str):
    result = jobs.resume_job(job_id)
    if not result: raise HTTPException(404, "Job not found.")
    return result

@app.post("/api/jobs/{job_id}/cancel")
def cancel_job(job_id: str):
    return jobs.cancel_job(job_id)

@app.delete("/api/jobs/{job_id}")
def delete_job(job_id: str):
    jobs.delete_job(job_id)
    return {"deleted": True}

@app.get("/api/jobs/{job_id}/audio")
def audio(job_id: str):
    path = jobs.JOBS / job_id / "output.mp3"
    if not path.exists(): raise HTTPException(404, "Audio is not ready.")
    return FileResponse(path, media_type="audio/mpeg", filename=f"voxora-{job_id}.mp3")

app.mount("/", StaticFiles(directory=ROOT / "frontend", html=True), name="frontend")
