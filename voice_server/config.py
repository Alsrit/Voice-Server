"""Basic configuration with environment overrides.

The server stores downloaded Piper voices and Whisper STT models under the
user's home directory by default.  For deployments where the cache location or
network behaviour needs to be tweaked, the following environment variables are
honoured:

``PIPER_VOICES_DIR``
    Directory for Piper voice files (defaults to
    ``~/.local/share/piper-tts/piper-voices``).

``WHISPER_CACHE_DIR``
    Directory for Whisper model cache (defaults to ``~/.cache/faster_whisper_hub``).

``USE_LOCAL_ONLY_STT``
    If set to ``"0"`` the server is allowed to download models on demand.  Any
    other value keeps the default offline behaviour.
"""

import os
from pathlib import Path


VOICES_DIR = Path(os.environ.get("PIPER_VOICES_DIR", Path.home() / ".local/share/piper-tts/piper-voices"))
VOICES_DIR.mkdir(parents=True, exist_ok=True)

STT_CACHE = Path(os.environ.get("WHISPER_CACHE_DIR", Path.home() / ".cache/faster_whisper_hub"))
STT_CACHE.mkdir(parents=True, exist_ok=True)

USE_LOCAL_ONLY_STT = os.environ.get("USE_LOCAL_ONLY_STT", "1") != "0"

