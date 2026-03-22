# Smart Telegram Uploader — container image for VPS / cloud VM
# Thumbnail generation uses ffmpeg (see core/extractor.py).

FROM python:3.11-slim-bookworm

RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

ENV PYTHONUNBUFFERED=1

# Interactive menu: run with a TTY, e.g. docker compose run --rm app
CMD ["python", "-u", "main.py"]
