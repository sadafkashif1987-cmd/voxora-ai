# Voxora AI

A local-first, self-hosted voice generation website using Chatterbox Multilingual V3, FastAPI, vanilla HTML/CSS/JS and FFmpeg. The interface has no external font or API dependency.

## Important notes
- Use only your own voice, or a voice for which you have explicit permission. The UI requires an acknowledgement and the backend records that acknowledgement with each job.
- Never use generated audio to impersonate someone, deceive people, commit fraud, or misrepresent a recording as authentic.
- Chatterbox outputs include a built-in PerTh watermark. This project does not remove or alter it.
- The app binds to `127.0.0.1` by default. Do not expose it publicly without adding authentication, HTTPS, rate limits, and a security review.
- No app credits, subscription, or application-level text quota are implemented. Actual speed and practical input capacity depend on GPU VRAM, RAM, disk space, and generation time.
- The Chatterbox repository is MIT-licensed but its maintainers announced in August 2026 that it is archived/retired research and no longer maintained. Review the license and model card before use.

## Project layout
```
voxora_ai/
├── backend/
│   ├── main.py
│   ├── engine.py
│   ├── jobs.py
│   └── text_splitter.py
├── frontend/
│   ├── index.html
│   ├── styles.css
│   └── app.js
├── data/
│   ├── voices/
│   └── jobs/
├── requirements.txt
├── run_windows.bat
├── run_colab.py
└── README.md
```

## Stage 1 — create the environment

### Windows + NVIDIA GPU
1. Install Python 3.11 (64-bit).
2. Install a compatible NVIDIA driver.
3. Install FFmpeg and make sure `ffmpeg -version` works in Command Prompt.
4. Open Command Prompt in this folder.
5. Create and activate a virtual environment:
   ```bat
   py -3.11 -m venv .venv
   .venv\Scripts\activate
   python -m pip install --upgrade pip
   ```
6. Install a CUDA-enabled PyTorch build matching your installed driver by following the official PyTorch selector: https://pytorch.org/get-started/locally/
7. Install the remaining packages:
   ```bat
   pip install -r requirements.txt
   ```
8. Start the website:
   ```bat
   run_windows.bat
   ```
9. Open http://127.0.0.1:8000

### Google Colab
1. Create a new Colab notebook and select a GPU runtime.
2. Upload/unzip this project into `/content/voxora_ai`.
3. Install FFmpeg with `!apt-get -qq update && apt-get -qq install -y ffmpeg`.
4. Install a compatible CUDA PyTorch build if the runtime does not already have one, then run `!pip install -r /content/voxora_ai/requirements.txt`.
5. Run:
   ```python
   %cd /content/voxora_ai
   !python run_colab.py
   ```
6. The app prints a localhost URL. To access it from the same Colab runtime use the notebook's port forwarding feature if available. Do not publish an unauthenticated public tunnel.

## Stage 2 — first launch / model check
The model is loaded lazily when the first job starts. The first run downloads model weights, so it needs internet once and several GB of disk space. The model then runs locally. Check:
- `torch.cuda.is_available()` is `True`
- FFmpeg is available
- You have enough free disk space for source audio, chunk WAV files, and the final MP3.

## Stage 3 — progressive tests
The backend has a `VOXORA_MOCK=1` mode that tests the website, job queue, checkpoint/resume logic, chunk persistence and FFmpeg joining without loading a speech model. It creates silent WAV chunks, so it is a software-pipeline test, not a voice-quality test.

Windows mock test:
```bat
set VOXORA_MOCK=1
run_windows.bat
```
Then submit test text of 500 characters, 5,000 characters, and 100,000 characters from the UI. Confirm each job completes, progress advances, and an MP3 can be downloaded. Remove `VOXORA_MOCK` or set it to `0` for real speech.

Recommended real model test order:
1. 500 characters: listen for language/voice quality and inspect the MP3.
2. 5,000 characters: verify checkpoints and resume after pausing.
3. 100,000 characters: verify storage capacity, long-running job progress, and final audio duration.

I cannot claim these GPU/model tests have run on your computer: this package has been prepared for you to run. Only the source-level tests included below can be performed without your GPU and model download.

## Long text behavior
Chatterbox's demo implementation documents a short per-inference input limit (300 characters in its demo). Voxora splits at sentence boundaries and targets chunks up to 260 characters. An unusually long sentence is split at word boundaries. Each completed WAV chunk is saved before the next chunk starts. A job can resume from the next missing chunk after a server restart by pressing Resume in the UI.

## Privacy and deletion
- Files stay under `data/` on your computer.
- Use the Delete controls to remove a voice sample or a completed job and its audio.
- Do not store other people's voice samples without their explicit permission.
- This is a local prototype, not a hardened multi-user production service.

## Troubleshooting
- `CUDA out of memory`: close other GPU applications; use a smaller GPU workload; try a GPU with more VRAM. This app does not silently switch to a paid API.
- `ffmpeg not found`: install FFmpeg and add its `bin` directory to PATH, then reopen the terminal.
- `No module named chatterbox`: check that `pip install -r requirements.txt` completed in the active virtual environment.
- Slow generation: 100,000 characters can take a long time. The estimate is updated from observed chunk speed and becomes more accurate as the job runs.
- Hindi output: choose Hindi (`hi`) and use Hindi text. Matching the sample language to the generated text can improve accent consistency.

## License
This application scaffold is provided as-is. Chatterbox has its own MIT license and model terms; check the upstream repository before redistributing weights or this application.
