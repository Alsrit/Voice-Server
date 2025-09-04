from fastapi import FastAPI

from .piper import router as piper_router
from .stt import router as stt_router
from .ui import router as ui_router

app = FastAPI(title="Offline Voice Server")
app.include_router(ui_router)
app.include_router(piper_router)
app.include_router(stt_router)

__all__ = ["app"]
