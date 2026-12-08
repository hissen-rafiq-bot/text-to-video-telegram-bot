"""Text -> narrated video. Free tools only: edge-tts (Microsoft neural voices, no key), Pillow, ffmpeg."""
import asyncio, os, re, subprocess, tempfile, random
import edge_tts
import audio
import arabic_reshaper
from bidi.algorithm import get_display
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1280, 720, 25
HERE = os.path.dirname(os.path.abspath(__file__))
def _find_font():
    for p in (os.path.join(HERE, "fonts", "NotoNaskhArabic-Bold.ttf"), os.path.join(HERE, "NotoNaskhArabic-Bold.ttf")):
        if os.path.exists(p):
            return p
    raise FileNotFoundError("NotoNaskhArabic-Bold.ttf missing")


FONT_BOLD = _find_font()

VOICES = {
    # Egypt
    "salma": "ar-EG-SalmaNeural", "shakir": "ar-EG-ShakirNeural",
    # Saudi Arabia
    "zariyah": "ar-SA-ZariyahNeural", "hamed": "ar-SA-HamedNeural",
    # Algeria / Tunisia / Morocco / Libya
    "amina": "ar-DZ-AminaNeural", "ismael": "ar-DZ-IsmaelNeural",
    "reem": "ar-TN-ReemNeural", "hedi": "ar-TN-HediNeural",
    "mouna": "ar-MA-MounaNeural", "jamal": "ar-MA-JamalNeural",
    "iman": "ar-LY-ImanNeural", "omar": "ar-LY-OmarNeural",
    # Levant
    "sana": "ar-JO-SanaNeural", "taim": "ar-JO-TaimNeural",
    "layla": "ar-LB-LaylaNeural", "rami": "ar-LB-RamiNeural",
    "amany": "ar-SY-AmanyNeural", "laith": "ar-SY-LaithNeural",
    # Gulf, Iraq, Yemen
    "fatima": "ar-AE-FatimaNeural", "hamdan": "ar-AE-HamdanNeural",
    "noura": "ar-KW-NouraNeural", "fahed": "ar-KW-FahedNeural",
    "amal": "ar-QA-AmalNeural", "moaz": "ar-QA-MoazNeural",
    "laila": "ar-BH-LailaNeural", "ali": "ar-BH-AliNeural",
    "aysha": "ar-OM-AyshaNeural", "abdullah": "ar-OM-AbdullahNeural",
    "rana": "ar-IQ-RanaNeural", "bassel": "ar-IQ-BasselNeural",
    "maryam": "ar-YE-MaryamNeural", "saleh": "ar-YE-SalehNeural",
    # English / French
    "jenny": "en-US-JennyNeural", "guy": "en-US-GuyNeural", "aria": "en-US-AriaNeural",
    "ryan": "en-GB-RyanNeural", "sonia": "en-GB-SoniaNeural",
    "denise": "fr-FR-DeniseNeural", "henri": "fr-FR-HenriNeural",
}
VOICE_INFO = {
    "salma": "مصر - أنثى", "shakir": "مصر - ذكر", "zariyah": "السعودية - أنثى", "hamed": "السعودية - ذكر",
    "amina": "الجزائر - أنثى", "ismael": "الجزائر - ذكر", "reem": "تونس - أنثى", "hedi": "تونس - ذكر",
    "mouna": "المغرب - أنثى", "jamal": "المغرب - ذكر", "iman": "ليبيا - أنثى", "omar": "ليبيا - ذكر",
    "sana": "الأردن - أنثى", "taim": "الأردن - ذكر", "layla": "لبنان - أنثى", "rami": "لبنان - ذكر",
    "amany": "سوريا - أنثى", "laith": "سوريا - ذكر", "fatima": "الإمارات - أنثى", "hamdan": "الإمارات - ذكر",
    "noura": "الكويت - أنثى", "fahed": "الكويت - ذكر", "amal": "قطر - أنثى", "moaz": "قطر - ذكر",
    "laila": "البحرين - أنثى", "ali": "البحرين - ذكر", "aysha": "عمان - أنثى", "abdullah": "عمان - ذكر",
    "rana": "العراق - أنثى", "bassel": "العراق - ذكر", "maryam": "اليمن - أنثى", "saleh": "اليمن - ذكر",
    "jenny": "English US - female", "guy": "English US - male", "aria": "English US - female",
    "ryan": "English UK - male", "sonia": "English UK - female", "denise": "Francais - femme", "henri": "Francais - homme",
}
DEFAULT_VOICE = "salma"

PALETTES = [((15, 32, 68), (66, 28, 110)), ((8, 60, 70), (20, 110, 90)),
            ((70, 24, 40), (150, 70, 40)), ((20, 20, 50), (30, 90, 150)),
            ((30, 50, 30), (90, 120, 40))]


def split_sentences(text, max_chars=110):
    text = re.sub(r"\s+", " ", text.strip())
    parts = re.split(r"(?<=[\.\!\?؟،,;؛\n])\s+", text)
    out = []
    for p in parts:
        p = p.strip()
        while len(p) > max_chars:  # break long pieces at a space
            cut = p.rfind(" ", 0, max_chars)
            cut = cut if cut > 20 else max_chars
            out.append(p[:cut].strip()); p = p[cut:].strip()
        if p:
            out.append(p)
    # merge very short pieces with the next one
    merged = []
    for p in out:
        if merged and len(merged[-1]) < 25:
            merged[-1] += " " + p
        else:
            merged.append(p)
    return merged


from PIL import features
HAS_RAQM = features.check("raqm")


def shape(line):
    # With libraqm Pillow shapes and orders Arabic itself; otherwise do it by hand.
    return line if HAS_RAQM else get_display(arabic_reshaper.reshape(line))


def wrap(draw, text, font, maxw):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(shape(t), font=font) <= maxw:
            cur = t
        else:
            if cur: lines.append(cur)
            cur = w
    if cur: lines.append(cur)
    return lines


def render_slide(text, idx, total, path):
    c1, c2 = PALETTES[idx % len(PALETTES)]
    img = Image.new("RGB", (W, H))
    px = img.load()
    for y in range(H):  # vertical gradient
        t = y / H
        row = tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3))
        for x in range(W):
            px[x, y] = row
    d = ImageDraw.Draw(img, "RGBA")
    rnd = random.Random(idx)
    for _ in range(6):  # soft decorative circles
        r = rnd.randint(60, 220); x = rnd.randint(0, W); y = rnd.randint(0, H)
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, 14))
    size = 64
    while True:
        font = ImageFont.truetype(FONT_BOLD, size)
        lines = wrap(d, text, font, W - 200)
        if len(lines) * size * 1.7 <= H - 200 or size <= 34:
            break
        size -= 4
    lh = int(size * 1.7)
    y = (H - lh * len(lines)) // 2
    for ln in lines:
        s = shape(ln)
        w = d.textlength(s, font=font)
        d.text(((W - w) / 2 + 3, y + 3), s, font=font, fill=(0, 0, 0, 120))
        d.text(((W - w) / 2, y), s, font=font, fill=(255, 255, 255, 255))
        y += lh
    bar_w = int((W - 200) * (idx + 1) / total)  # progress bar
    d.rounded_rectangle([100, H - 40, W - 100, H - 32], 4, fill=(255, 255, 255, 50))
    d.rounded_rectangle([W - 100 - bar_w, H - 40, W - 100, H - 32], 4, fill=(255, 255, 255, 220))
    img.save(path)


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr[-800:])
    return r.stdout


def duration(path):
    return float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                      "-of", "csv=p=0", path]).strip())


async def tts(text, voice, path, retries=5):
    last = None
    for _ in range(retries):
        try:
            await edge_tts.Communicate(text, voice).save(path)
            if os.path.getsize(path) > 500:
                return
        except Exception as e:
            last = e
            await asyncio.sleep(2 + 2 * _)
    raise RuntimeError(f"voice generation failed: {last}")


async def make_video(text, out_path, voice_key=DEFAULT_VOICE, max_slides=40, music=True, music_style='calm', sfx='mix'):
    voice = VOICES.get(voice_key, VOICES[DEFAULT_VOICE])
    sents = split_sentences(text)[:max_slides]
    if not sents:
        raise ValueError("empty text")
    with tempfile.TemporaryDirectory() as td:
        clips = []
        starts = []
        t_acc = 0.0
        for i, s in enumerate(sents):
            mp3 = f"{td}/a{i}.mp3"; png = f"{td}/s{i}.png"; clip = f"{td}/c{i}.mp4"
            await tts(s, voice, mp3)
            render_slide(s, i, len(sents), png)
            d = duration(mp3) + 0.5
            frames = int(d * FPS)
            vf = (f"zoompan=z='min(zoom+0.0006,1.08)':d={frames}:s={W}x{H}:fps={FPS},"
                  f"fade=t=in:st=0:d=0.4,fade=t=out:st={max(d-0.4,0):.2f}:d=0.4,format=yuv420p")
            run(["ffmpeg", "-y", "-loop", "1", "-i", png, "-i", mp3, "-vf", vf,
                 "-af", "apad=pad_dur=0.5", "-t", f"{d:.2f}", "-c:v", "libx264", "-preset", "veryfast",
                 "-c:a", "aac", "-ar", "44100", "-ac", "2", "-shortest", clip])
            clips.append(clip)
            starts.append(t_acc); t_acc += duration(clip)
        lst = f"{td}/list.txt"
        with open(lst, "w") as f:
            for c in clips: f.write(f"file '{c}'\n")
        raw = f"{td}/raw.mp4"
        run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", raw])
        if not music:
            os.replace(raw, out_path)
            return out_path
        bed = f"{td}/bed.wav"
        audio.build_bed(bed, starts, duration(raw), music_style, sfx)
        fc = ("[1:a]volume=0.4[b];[b][0:a]sidechaincompress=threshold=0.02:ratio=10:attack=20:release=500[duck];"
              "[0:a][duck]amix=inputs=2:duration=first:normalize=0[a]")
        run(["ffmpeg", "-y", "-i", raw, "-i", bed, "-filter_complex", fc, "-map", "0:v", "-map", "[a]",
             "-c:v", "copy", "-c:a", "aac", "-movflags", "+faststart", out_path])
    return out_path


if __name__ == "__main__":
    import sys
    asyncio.run(make_video(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else DEFAULT_VOICE))
