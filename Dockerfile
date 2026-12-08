FROM python:3.11-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg libraqm0 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN cp "$(ls /app/*NotoNaskhArabic-Bold.ttf | head -1)" /app/NotoNaskhArabic-Bold.ttf
CMD ["python", "bot.py"]
