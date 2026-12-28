import os
from pathlib import Path
import numpy as np
import soundfile as sf

_model = None

def _load_model():
    global _model
    if _model is None:
        import torch
        from chatterbox.mtl_tts import ChatterboxMultilingualTTS
        device = "cuda" if torch.cuda.is_available() else "cpu"
        _model = ChatterboxMultilingualTTS.from_pretrained(device=device, t3_model="v3")
    return _model

def synthesize(text: str, language: str, voice_path: str, output_path: str):
    if os.getenv("VOXORA_MOCK", "0") == "1":
        # Silent WAV for testing the queue and FFmpeg pipeline only.
        sf.write(output_path, np.zeros(2400, dtype=np.float32), 24000)
        return
    model = _load_model()
    wav = model.generate(text, language_id=language, audio_prompt_path=voice_path)
    audio = wav.squeeze().detach().cpu().numpy()
    sf.write(output_path, audio, model.sr)
