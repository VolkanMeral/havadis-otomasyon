"""Instagram Reels tanı: varyantlar için medya kabı açar, yükler, işlenmesini bekler. YAYINLAMAZ."""
import json, os, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import havadis_bot as bot

KAYNAK = "reklam/ruyahome/rh1-magaza-yenileniyor.mp4"
os.makedirs("cikti/tani", exist_ok=True)

def ff(cikti, *args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args, cikti], check=True)
    return cikti

V = ["-c:v", "libx264", "-profile:v", "high", "-level", "4.0", "-pix_fmt", "yuv420p", "-g", "60", "-crf", "25",
     "-maxrate", "3000k", "-bufsize", "6000k", "-movflags", "+faststart"]
A = ["-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2"]
varyant = {
    "asil": KAYNAK,
    "sessiz": ff("cikti/tani/sessiz.mp4", "-i", KAYNAK, "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
                 "-map", "0:v", "-map", "1:a", "-shortest", *V, *A),
    "ilk20sn": ff("cikti/tani/ilk20.mp4", "-i", KAYNAK, "-t", "20", *V, *A),
    "720p": ff("cikti/tani/720.mp4", "-i", KAYNAK, "-vf", "scale=720:1280", *V, *A),
}

def dene(ad, video, metin=None):
    veri = {"media_type": "REELS", "upload_type": "resumable", "access_token": bot.PAGE_TOKEN, "share_to_feed": "true"}
    if metin:
        veri["caption"] = metin
    asama = "kap"
    try:
        kap = bot.kontrol(bot.HTTP.post(bot.graph(f"{bot.IG_USER_ID}/media"), data=veri, timeout=60))
        asama = "yukleme"
        adres = kap.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{bot.GRAPH_VERSION}/{kap['id']}"
        bot._yukle(adres, video)
        asama = "isleme"
        bot.ig_bekle(kap["id"], deneme=60, aralik=5)
        return f"OK (işlendi, yayınlanmadı) {os.path.getsize(video)//1024} KB"
    except Exception as e:
        return f"HATA [{asama}] {str(e)[:200]}"

sonuc = {ad: dene(ad, v) for ad, v in varyant.items()}
d = json.load(open("reklam/reklamlar.json"))
r = next(x for x in (d if isinstance(d, list) else d["reklamlar"]) if x["id"] == "ruyahome-2026-12-01")
if r:
    sonuc["720p+metin"] = dene("720p+metin", varyant["720p"], r["metin"])
for k, v in sonuc.items():
    print(f"TANI {k}: {v}")
