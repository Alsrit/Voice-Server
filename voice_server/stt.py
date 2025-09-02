import os
import shutil
import tempfile
from typing import Dict, List

from fastapi import APIRouter, BackgroundTasks, File, Form, HTTPException, UploadFile
from huggingface_hub import snapshot_download
from faster_whisper import WhisperModel

from .config import STT_CACHE, USE_LOCAL_ONLY_STT

router = APIRouter()

WHISPER_MODELS = {
    "tiny": "guillaumekln/faster-whisper-tiny",
    "base": "guillaumekln/faster-whisper-base",
    "small": "guillaumekln/faster-whisper-small",
    "medium": "guillaumekln/faster-whisper-medium",
    "large-v2": "guillaumekln/faster-whisper-large-v2",
    "large-v3": "guillaumekln/faster-whisper-large-v3",
}

_download_status: Dict[str, str] = {}

# keep models in memory to avoid expensive reloads on every request
_model_cache: Dict[str, WhisperModel] = {}


def _download_whisper(size: str) -> None:
    repo = WHISPER_MODELS.get(size)
    if not repo:
        _download_status[size] = "unknown-model"
        return
    try:
        snapshot_download(repo_id=repo, cache_dir=STT_CACHE / size, local_files_only=False)
        _download_status[size] = "done"
    except Exception as e:  # pragma: no cover - network errors
        _download_status[size] = f"error: {e}"


@router.get("/stt/models")
async def stt_models() -> Dict[str, List[str]]:
    models = [p.name for p in STT_CACHE.iterdir() if p.is_dir()]
    return {"models": models}


@router.post("/stt/prefetch")
async def stt_prefetch(size: str, background: BackgroundTasks) -> Dict[str, str]:
    _download_status[size] = "downloading"
    background.add_task(_download_whisper, size)
    return {"status": "downloading"}


@router.get("/stt/prefetch/status")
async def stt_prefetch_status(size: str) -> Dict[str, str]:
    return {"status": _download_status.get(size, "absent")}


@router.post("/stt/purge")
async def stt_purge(size: str) -> Dict[str, str]:
    path = STT_CACHE / size
    if path.exists():
        shutil.rmtree(path)
    return {"status": "deleted"}


@router.post("/stt")
async def stt(
    audio: UploadFile = File(...),
    model_size: str = Form("small"),
    language: str = Form("ru"),
    vad_filter: bool = Form(True),
    beam_size: int = Form(5),
    best_of: int = Form(5),
    temperature: float = Form(0.0),
    device: str = Form("cpu"),
    compute_type: str | None = Form(None),
):
    if model_size not in WHISPER_MODELS:
        raise HTTPException(404, detail="Unknown model size")

    # choose sensible default compute type based on device
    if compute_type is None:
        compute_type = "float16" if device != "cpu" else "int8"

    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".wav")
    try:
        tmp.write(await audio.read())
        tmp.close()

        if model_size not in _model_cache:
            _model_cache[model_size] = WhisperModel(
                model_size,
                device=device,
                compute_type=compute_type,
                cache_dir=str(STT_CACHE),
                local_files_only=USE_LOCAL_ONLY_STT,
            )
        model = _model_cache[model_size]

        segments, info = model.transcribe(
            tmp.name,
            language=language,
            vad_filter=vad_filter,
            beam_size=beam_size,
            best_of=best_of,
            temperature=temperature,
        )
        text = "".join(segment.text for segment in segments)
    finally:
        os.unlink(tmp.name)
    return {"text": text}
