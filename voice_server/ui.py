from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse

router = APIRouter()

HTML_DIR = Path(__file__).parent / "static"


@router.get("/", response_class=FileResponse)
async def index() -> FileResponse:
    """Serve the demo HTML interface."""
    return FileResponse(HTML_DIR / "index.html")
