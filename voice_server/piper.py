import io
import subprocess
import wave
from typing import Dict, List

import numpy as np
from fastapi import APIRouter, Form, HTTPException
from fastapi.responses import StreamingResponse
from piper import PiperVoice

from .config import VOICES_DIR

router = APIRouter()

_piper_cache: Dict[str, PiperVoice] = {}

PRESETS: Dict[str, Dict[str, str]] = {
    "irina-medium": {
        "alias": "irina",
        "onnx_url": "https://huggingface.co/rhasspy/piper-voices/resolve/main/ru/RU/irina/medium/irina-medium.onnx",
        "json_url": "https://huggingface.co/rhasspy/piper-voices/resolve/main/ru/RU/irina/medium/irina-medium.onnx.json",
    },
    "denis-medium": {
        "alias": "denis",
        "onnx_url": "https://huggingface.co/rhasspy/piper-voices/resolve/main/ru/RU/denis/medium/denis-medium.onnx",
        "json_url": "https://huggingface.co/rhasspy/piper-voices/resolve/main/ru/RU/denis/medium/denis-medium.onnx.json",
    },
    "amy-medium": {
        "alias": "amy",
        "onnx_url": "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/US/amy/medium/amy-medium.onnx",
        "json_url": "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/US/amy/medium/amy-medium.onnx.json",
    },
    "irina-high": {
        "alias": "irina-high",
        "onnx_url": "https://huggingface.co/rhasspy/piper-voices/resolve/main/ru/RU/irina/high/irina-high.onnx",
        "json_url": "https://huggingface.co/rhasspy/piper-voices/resolve/main/ru/RU/irina/high/irina-high.onnx.json",
    },
    "amy-high": {
        "alias": "amy-high",
        "onnx_url": "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/US/amy/high/amy-high.onnx",
        "json_url": "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/US/amy/high/amy-high.onnx.json",
    },
}


def _load_voice(alias: str) -> PiperVoice:
    if alias in _piper_cache:
        return _piper_cache[alias]
    model_path = VOICES_DIR / f"{alias}.onnx"
    config_path = VOICES_DIR / f"{alias}.onnx.json"
    if not model_path.exists() or not config_path.exists():
        raise HTTPException(404, detail="Voice not found")
    voice = PiperVoice.load(str(model_path), str(config_path))
    _piper_cache[alias] = voice
    return voice


def _np_to_wav_bytes(audio: np.ndarray, sample_rate: int) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes((audio * 32767).astype(np.int16).tobytes())
    return buf.getvalue()


@router.get("/voices")
async def list_voices() -> Dict[str, List[str]]:
    voices = [p.stem for p in VOICES_DIR.glob("*.onnx")]
    return {"voices": voices}


@router.get("/piper/preset/{preset}")
async def get_preset(preset: str) -> Dict[str, str]:
    if preset not in PRESETS:
        raise HTTPException(404, detail="Unknown preset")
    return PRESETS[preset]


@router.post("/piper/download")
async def download_voice(payload: Dict[str, str]) -> Dict[str, str]:
    alias = payload.get("alias")
    onnx_url = payload.get("onnx_url")
    json_url = payload.get("json_url")
    if not alias or not onnx_url or not json_url:
        raise HTTPException(400, detail="alias, onnx_url, json_url required")
    for url, path in [
        (onnx_url, VOICES_DIR / f"{alias}.onnx"),
        (json_url, VOICES_DIR / f"{alias}.onnx.json"),
    ]:
        import requests
        r = requests.get(url)
        if r.status_code != 200:
            raise HTTPException(424, detail=f"Failed downloading {url}")
        path.write_bytes(r.content)
    return {"status": "ok"}


@router.post("/piper/delete")
async def delete_voice(alias: str) -> Dict[str, str]:
    removed = False
    for ext in ["onnx", "onnx.json"]:
        p = VOICES_DIR / f"{alias}.{ext}"
        if p.exists():
            p.unlink()
            removed = True
    _piper_cache.pop(alias, None)
    if not removed:
        raise HTTPException(404, detail="Voice not found")
    return {"status": "deleted"}


@router.post("/speak")
async def speak(
    text: str = Form(...),
    voice: str = Form("irina"),
    format: str = Form("wav"),
    sample_rate: int = Form(22050),
    enhance: bool = Form(False),
    speed: float = Form(1.0),
    pitch: int = Form(0),
    treble: int = Form(0),
    bass: int = Form(0),
    reverb: int = Form(0),
    gain: float = Form(0.0),
    hpf: int = Form(0),
    lpf: int = Form(0),
):
    voice_obj = _load_voice(voice)
    audio = voice_obj.synthesize(text)
    wav_bytes = _np_to_wav_bytes(audio, voice_obj.sample_rate)

    effects: List[str] = []
    if enhance:
        if speed != 1.0:
            effects += ["speed", str(speed)]
        if pitch:
            effects += ["pitch", str(pitch)]
        if treble:
            effects += ["treble", str(treble)]
        if bass:
            effects += ["bass", str(bass)]
        if reverb:
            effects += ["reverb", str(reverb)]
        if gain:
            effects += ["gain", str(gain)]
        if hpf:
            effects += ["highpass", str(hpf)]
        if lpf:
            effects += ["lowpass", str(lpf)]

    if effects:
        proc = subprocess.run(
            ["sox", "-t", "wav", "-", "-t", "wav", "-", *effects],
            input=wav_bytes,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        if proc.returncode != 0:
            raise HTTPException(500, detail=f"sox failed: {proc.stderr.decode()}")
        wav_bytes = proc.stdout

    output_bytes = wav_bytes
    if format != "wav" or sample_rate != voice_obj.sample_rate:
        cmd = ["ffmpeg", "-y", "-f", "wav", "-i", "pipe:0"]
        if sample_rate != voice_obj.sample_rate:
            cmd += ["-ar", str(sample_rate)]
        cmd += ["-f", format, "pipe:1"]
        proc = subprocess.run(cmd, input=wav_bytes, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if proc.returncode != 0:
            raise HTTPException(500, detail=f"ffmpeg failed: {proc.stderr.decode()}")
        output_bytes = proc.stdout

    media_type = {
        "wav": "audio/wav",
        "mp3": "audio/mpeg",
        "ogg": "audio/ogg",
        "flac": "audio/flac",
    }.get(format, "application/octet-stream")

    return StreamingResponse(io.BytesIO(output_bytes), media_type=media_type)
