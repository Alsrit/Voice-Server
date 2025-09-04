try:
    from voice_server import app
except ModuleNotFoundError as exc:  # pragma: no cover - missing deps
    raise SystemExit(
        "Dependencies missing. Install with: pip install -r requirements.txt"
    ) from exc


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
