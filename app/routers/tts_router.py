from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from pathlib import Path
import hashlib
import os

from pytune_llm.model_policy import model_for
from pytune_llm.speech import voice_for
from app.services.tts_service import generate_tts

router = APIRouter(prefix="/tts", tags=["tts"])
TTS_DIR = Path(os.getenv("TTS_AUDIO_DIR", "/tmp/pytune/tts"))
TTS_DIR.mkdir(parents=True, exist_ok=True)


class TTSRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=4096)
    lang: str = Field("en", pattern=r"^[a-zA-Z0-9_-]{1,32}$")
    voice: str = Field("alloy", pattern=r"^[a-zA-Z0-9_-]{1,64}$")


@router.post("/speak")
def speak(req: TTSRequest, request: Request):
    key = hashlib.sha1(f"{req.text}|{req.lang}|{req.voice}".encode()).hexdigest()
    legacy = TTS_DIR / f"tts_{key}_{req.lang}_{req.voice}.mp3"
    digest = hashlib.sha256(f"{key}|{model_for('TTS_MODEL')}|{voice_for(req.lang)}".encode()).hexdigest()
    path = TTS_DIR / f"tts_{digest}.mp3"
    if not path.is_file() and legacy.is_file() and legacy.stat().st_size:
        path = legacy
    cached = path.is_file() and path.stat().st_size > 0
    if not cached:
        try:
            generate_tts(text=req.text, output_path=path, voice=req.voice, lang=req.lang)
        except Exception as exc:
            raise HTTPException(status_code=503, detail="Speech unavailable") from exc

    scheme = request.headers.get("x-forwarded-proto", request.url.scheme)
    return {
        "audio_url": f"{scheme}://{request.headers.get('host')}/tts/audio/{path.name}",
        "cached": cached,
    }
