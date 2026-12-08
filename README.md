# Telegram text-to-video bot (free)
Send text, get a video: animated slides, natural Microsoft neural voice (39 voices: Arabic of every country, English, French), automatic background music (calm/happy/epic/dreamy) and varied sound effects. No paid API, no keys.

Commands: /voices, /voice name, /music style, /sfx set, /settings. Voice-note input needs a free GROQ_API_KEY (optional).

## Run on a PC / Termux
pip install -r requirements.txt, install ffmpeg, set environment variable BOT_TOKEN, run python bot.py

## Run free on Render
New Web Service from this repo, Runtime Docker, instance Free, environment variable BOT_TOKEN. The bot switches to webhook mode by itself. Free services sleep after 15 min idle; the first message after that wakes it (30-60 s).
