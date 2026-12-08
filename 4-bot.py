import asyncio, logging, os, tempfile, json
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, ContextTypes, filters
from video import make_video, VOICES, VOICE_INFO, DEFAULT_VOICE
from audio import STYLES, SFX_SETS

logging.basicConfig(level=logging.INFO)
TOKEN = os.environ.get("BOT_TOKEN")
GROQ_KEY = os.environ.get("GROQ_API_KEY")  # optional, only for voice-message input
MAX_CHARS = 1500
BUSY = asyncio.Lock()  # one video at a time on a free host

HELP = ("مرحبا! ابعتلي نص وأنا أحوله لفيديو بصوت عصبي طبيعي مع موسيقى ومؤثرات.\n"
        "الأوامر:\n"
        "/voices قائمة الأصوات (أكثر من 30 صوت)\n/voice اسم_الصوت لتغيير الصوت\n"
        "/music calm|happy|epic|dreamy|none لنوع الموسيقى\n"
        "/sfx mix|soft|punchy|none لنوع المؤثرات الصوتية\n"
        "/settings إعداداتك الحالية\n"
        f"الحد الأقصى {MAX_CHARS} حرف للفيديو الواحد.")


async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(HELP)


async def voices(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    lines = [f"{k}  -  {VOICE_INFO.get(k, v)}" for k, v in VOICES.items()]
    await update.message.reply_text("الأصوات (اكتب /voice واسم الصوت):\n" + "\n".join(lines))


async def voice_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not ctx.args or ctx.args[0] not in VOICES:
        await update.message.reply_text("اكتب مثلا: /voice shakir\nشوف /voices")
        return
    ctx.user_data["voice"] = ctx.args[0]
    await update.message.reply_text(f"تم. الصوت الآن: {ctx.args[0]}")


async def music_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    opts = list(STYLES) + ["none"]
    if not ctx.args or ctx.args[0] not in opts:
        await update.message.reply_text("اكتب مثلا: /music epic\nالخيارات: " + " ".join(opts))
        return
    ctx.user_data["music"] = ctx.args[0]
    await update.message.reply_text(f"تم. الموسيقى: {ctx.args[0]}")


async def sfx_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    opts = list(SFX_SETS) + ["none"]
    if not ctx.args or ctx.args[0] not in opts:
        await update.message.reply_text("اكتب مثلا: /sfx punchy\nالخيارات: " + " ".join(opts))
        return
    ctx.user_data["sfx"] = ctx.args[0]
    await update.message.reply_text(f"تم. المؤثرات: {ctx.args[0]}")


async def settings_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    u = ctx.user_data
    await update.message.reply_text(f"الصوت: {u.get('voice', DEFAULT_VOICE)}\nالموسيقى: {u.get('music', 'calm')}\nالمؤثرات: {u.get('sfx', 'mix')}")


async def produce(update, ctx, text):
    msg = update.message
    if len(text) > MAX_CHARS:
        await msg.reply_text(f"النص طويل. الحد {MAX_CHARS} حرف.")
        return
    wait = await msg.reply_text("جاري صنع الفيديو... ممكن ياخذ دقيقة.")
    async with BUSY:
        with tempfile.TemporaryDirectory() as td:
            out = f"{td}/video.mp4"
            try:
                u = ctx.user_data
                await make_video(text, out, u.get("voice", DEFAULT_VOICE),
                                 music_style=u.get("music", "calm"), sfx=u.get("sfx", "mix"))
                await msg.reply_video(open(out, "rb"), supports_streaming=True,
                                      read_timeout=120, write_timeout=120)
            except Exception as e:
                logging.exception("video failed")
                await msg.reply_text("حصل خطأ في صنع الفيديو، جرب مرة ثانية بعد شوية.")
    await wait.delete()


async def on_text(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await produce(update, ctx, update.message.text)


def transcribe_groq(path):
    import urllib.request, uuid
    b = uuid.uuid4().hex
    data = open(path, "rb").read()
    body = (f"--{b}\r\nContent-Disposition: form-data; name=\"model\"\r\n\r\nwhisper-large-v3\r\n"
            f"--{b}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"a.ogg\"\r\n"
            f"Content-Type: audio/ogg\r\n\r\n").encode() + data + f"\r\n--{b}--\r\n".encode()
    req = urllib.request.Request("https://api.groq.com/openai/v1/audio/transcriptions", body,
                                 {"Authorization": f"Bearer {GROQ_KEY}",
                                  "Content-Type": f"multipart/form-data; boundary={b}"})
    return json.load(urllib.request.urlopen(req, timeout=60))["text"]


async def on_voice(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not GROQ_KEY:
        await update.message.reply_text("الرسائل الصوتية غير مفعلة بعد. اكتب النص أو فعّل مفتاح GROQ_API_KEY المجاني.")
        return
    f = await (update.message.voice or update.message.audio).get_file()
    with tempfile.TemporaryDirectory() as td:
        p = f"{td}/in.ogg"
        await f.download_to_drive(p)
        try:
            text = await asyncio.to_thread(transcribe_groq, p)
        except Exception:
            await update.message.reply_text("ما قدرت أفهم الصوت. جرب تكتب النص.")
            return
    await update.message.reply_text(f"فهمت: {text}")
    await produce(update, ctx, text)


def main():
    if not TOKEN:
        raise SystemExit("Set BOT_TOKEN environment variable")
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler(["start", "help"], start))
    app.add_handler(CommandHandler("voices", voices))
    app.add_handler(CommandHandler("voice", voice_cmd))
    app.add_handler(CommandHandler("music", music_cmd))
    app.add_handler(CommandHandler("sfx", sfx_cmd))
    app.add_handler(CommandHandler("settings", settings_cmd))
    app.add_handler(MessageHandler(filters.VOICE | filters.AUDIO, on_voice))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    url = os.environ.get("RENDER_EXTERNAL_URL") or os.environ.get("WEBHOOK_URL")
    if url:  # hosted (Render): Telegram calls us, so a sleeping free service wakes up on a message
        import hashlib
        path = hashlib.sha256(TOKEN.encode()).hexdigest()[:32]
        app.run_webhook(listen="0.0.0.0", port=int(os.environ.get("PORT", "10000")),
                        url_path=path, webhook_url=f"{url.rstrip('/')}/{path}",
                        drop_pending_updates=False)
    else:
        app.run_polling()


if __name__ == "__main__":
    main()
