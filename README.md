# Voice-Server

# Offline Voice Server (Piper TTS + Faster-Whisper STT)

Модульный сервис для **синтеза** (Piper) и **распознавания** речи (Faster-Whisper) с удобной веб-мордачкой:
- менеджер голосов Piper (скачать/удалить/список),
- менеджер моделей Whisper (скачать/удалить/список/статус),
- улучшение TTS c SoX (пресеты + ручные настройки),
- оффлайн-режим для STT: при распознавании **не лезет в интернет**, если модели уже в кэше.

## Требования

- Python 3.11+
- `ffmpeg`, `sox`
- Дисковое место: Piper-голос ~60–200 МБ; Whisper: `tiny`~150 МБ, `small`~500 МБ, `medium`~1.5 ГБ, `large-v3`~3.1 ГБ

## Переменные окружения

Для более гибкой настройки можно определить:

- `PIPER_VOICES_DIR` — где хранить голоса Piper
- `WHISPER_CACHE_DIR` — каталог кэша моделей Whisper
- `USE_LOCAL_ONLY_STT` — `0` разрешит догрузку моделей из интернета при распознавании

## Быстрый старт

```bash
python3 -m venv ~/.venvs/voice
source ~/.venvs/voice/bin/activate

pip install -U fastapi uvicorn python-multipart piper-tts faster-whisper huggingface_hub
sudo apt -y install ffmpeg sox

# Скачать код и перейти в папку проекта
uvicorn voice_server:app --host 0.0.0.0 --port 8000
# или
python -m voice_server

Откройте http://<server-ip>:8000.

Загрузка голосов Piper

В блоке «Голоса Piper — менеджер» введите preset irina-medium → Заполнить → Скачать.
Доступны также denis-medium, amy-medium, irina-high, amy-high.
Файлы попадают в ~/.local/share/piper-tts/piper-voices.

Загрузка моделей STT

В блоке «Модели — менеджер»: выберите small → Скачать модель → Статус (ждём done).
Кэш моделей хранится в ~/.cache/faster_whisper_hub.

Примечание: large-v3 (~3.1 ГБ) требует явного подтверждения в UI.

Эндпоинты API

GET / — веб-интерфейс

GET /voices — голоса Piper

GET /piper/preset/{preset} — получить URL-ы по известному пресету

POST /piper/download — скачать голос Piper
JSON: { "alias": "irina", "onnx_url": "...onnx", "json_url": "...onnx.json" }

POST /piper/delete?alias=irina — удалить голос

POST /speak — синтез речи
Form-data:

text (string, required)

voice (alias из /voices, по умолч. irina)

format (wav|mp3|ogg|flac, default wav)

sample_rate (Гц, default 22050)

Улучшайзер: enhance(bool), speed(float), pitch(int), treble(int), bass(int), reverb(int), gain(float), hpf(int), lpf(int)

GET /stt/models — что лежит в кэше Whisper

POST /stt/prefetch?size=small — скачать модель Whisper (в кэш)

GET /stt/prefetch/status?size=small — статус докачки

POST /stt/purge?size=small — удалить модель из кэша

POST /stt — распознавание
Form-data:

audio (file, required)

model_size (tiny|base|small|medium|large-v3, default small)

language (ru|en|..., default ru)

vad_filter (true|false, default true)

доп.: beam_size, best_of, temperature, device (cpu|cuda, default cpu), compute_type (авто)

Примеры curl

TTS → WAV

curl -X POST http://localhost:8000/speak \
  -F 'text=Привет, это тест!' \
  -F 'voice=irina' \
  -F 'format=wav' \
  --output speech.wav


STT (после докачки модели)

# докачать small
curl -X POST 'http://localhost:8000/stt/prefetch?size=small'
# статус
curl 'http://localhost:8000/stt/prefetch/status?size=small'
# распознать
curl -X POST http://localhost:8000/stt \
  -F 'audio=@/path/to/file.wav' \
  -F 'model_size=small' \
  -F 'language=ru'

Продакшен (systemd)

Создайте /etc/systemd/system/voice-server.service:

[Unit]
Description=Offline Voice Server (Piper + Faster-Whisper)
After=network.target

[Service]
User=root
Environment="PATH=/root/.venvs/voice/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin"
WorkingDirectory=/root
ExecStart=/root/.venvs/voice/bin/uvicorn voice_server:app --host 0.0.0.0 --port 8000
Restart=on-failure
RestartSec=3

[Install]
WantedBy=multi-user.target


Запуск:

sudo systemctl daemon-reload
sudo systemctl enable --now voice-server
journalctl -u voice-server -f

Реверс-прокси (Nginx, опционально)
server {
    listen 80;
    server_name voice.example.com;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        client_max_body_size 64m;
    }
}

Тонкие настройки

Отключение сети при STT: по умолчанию распознавание оффлайн. Если надо разрешать онлайновые догрузки при /stt, установите переменную окружения `USE_LOCAL_ONLY_STT=0`.

Оптимальный баланс: используйте small для повседневной точности/скорости; medium — если важнее качество. large-v3 — только осознанно (3.1 ГБ).

Загруженные модели Whisper кэшируются в памяти для ускорения. Чтобы освободить память или переключиться на другую версию, перезапустите сервис.

Улучшение TTS: пресеты «Мягче», «Ярче», «Радио», «Комната», «Чистый». Можно комбинировать вручную (SoX-фильтры).

Устранение неполадок

424 Failed Dependency при STT — модель не скачана. Сначала /stt/prefetch?size=..., дождаться done.

Ошибка aplay/ALSA — это для живого вывода на устройство. Мы работаем через файлы/браузер, ALSA не нужен.

Медленная загрузка с HF — экспортируйте export HF_HUB_ENABLE_HF_TRANSFER=1 перед запуском сервиса (ускоренный транспорт).

Нехватает места — удалите модели через /stt/purge?size=... или Piper-голоса через UI.
