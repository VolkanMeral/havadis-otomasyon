#!/usr/bin/env python3
"""Bir yılın aylık toplamları: Instagram, Facebook, YouTube (sadece okuma). Sonuç: rapor/yillik_<yıl>.json
YIL değişkeni (varsayılan 2026). Eksik kalan günler ayrıca yazılır; eksik gün 0 sayılmaz."""
import datetime as dt
import json
import os
import re
import time
from collections import defaultdict

import havadis_bot as bot

YIL = int(os.getenv("YIL", "2026"))
simdi = dt.datetime.now(dt.timezone.utc)
bas = dt.datetime(YIL, 1, 1, tzinfo=dt.timezone.utc)
son = min(dt.datetime(YIL + 1, 1, 1, tzinfo=dt.timezone.utc), simdi)
GUNLER = [(bas + dt.timedelta(days=i)) for i in range((son - bas).days + (1 if son == simdi else 0))]
hatalar = {}


def al(yol, **p):
    p["access_token"] = bot.PAGE_TOKEN
    for d in range(3):
        try:
            j = bot.HTTP.get(bot.graph(yol), params=p, timeout=60).json()
        except Exception as e:
            j = {"error": {"message": type(e).__name__}}
        if "error" not in j:
            return j
        time.sleep(3 * (d + 1))
    raise RuntimeError(str(j["error"].get("message"))[:200])


def ozet(gunluk):
    """{gün: sayı} -> toplam, aylık toplam, kapsam"""
    ay = defaultdict(int)
    for g, v in gunluk.items():
        ay[g[:7]] += v
    eksik = [g.date().isoformat() for g in GUNLER if g.date().isoformat() not in gunluk]
    return {"toplam": sum(gunluk.values()), "aylik": dict(sorted(ay.items())), "gun": len(gunluk),
            "ilk": min(gunluk, default=None), "son": max(gunluk, default=None), "eksik_gun": len(eksik),
            "eksik": eksik[:40]}


sonuc = {"zaman": simdi.isoformat(timespec="seconds"), "yil": YIL, "instagram": {}, "facebook": {}}

IG = "views,total_interactions,likes,comments,shares,saves,website_clicks"
ig = defaultdict(dict)
ust_uste = 0
for g in GUNLER:
    try:
        j = al(f"{bot.IG_USER_ID}/insights", metric=IG, period="day", metric_type="total_value",
               since=int(g.timestamp()), until=int((g + dt.timedelta(days=1)).timestamp()))
        ust_uste = 0
        for d in j.get("data", []):
            v = d.get("total_value", {}).get("value")
            if isinstance(v, (int, float)):
                ig[d["name"]][g.date().isoformat()] = v
    except RuntimeError as e:
        hatalar.setdefault("instagram", []).append(f"{g.date()}: {e}")
        ust_uste += 1
        if ust_uste >= 8 and not ig:
            break
for m, v in ig.items():
    sonuc["instagram"][m] = ozet(v)

for m in ("page_media_view", "page_post_engagements", "page_views_total", "page_daily_follows_unique"):
    s, a = {}, bas
    while a < son:
        b = min(a + dt.timedelta(days=29), son)
        try:
            j = al(f"{bot.PAGE_ID}/insights", metric=m, period="day", since=int(a.timestamp()), until=int(b.timestamp()))
            for d in j.get("data", []):
                for v in d.get("values", []):
                    if v["end_time"][:4] == str(YIL) and isinstance(v.get("value"), (int, float)):
                        s[v["end_time"][:10]] = v["value"]
        except RuntimeError as e:
            hatalar.setdefault(m, []).append(f"{a.date()}: {e}")
        a = b
    sonuc["facebook"][m] = ozet(s)

for ad, yol, alan in (("instagram", bot.IG_USER_ID, "followers_count,media_count"), ("facebook", bot.PAGE_ID, "followers_count")):
    try:
        sonuc[ad]["hesap"] = {k: v for k, v in al(yol, fields=alan).items() if k != "id"}
    except RuntimeError as e:
        hatalar[ad + "_hesap"] = str(e)

try:
    import youtube
    if youtube.hazir_mi():
        bslk = {"Authorization": f"Bearer {youtube._erisim()}"}

        def yt(yol, **p):
            j = youtube.HTTP.get("https://www.googleapis.com/youtube/v3/" + yol, params=p, headers=bslk, timeout=30).json()
            if "error" in j:
                raise RuntimeError(j["error"].get("message", "")[:200])
            return j
        k = yt("channels", part="snippet,statistics,contentDetails", mine="true")["items"][0]
        liste, kimlik, sayfa = k["contentDetails"]["relatedPlaylists"]["uploads"], [], None
        while True:
            p = {"part": "contentDetails", "playlistId": liste, "maxResults": 50}
            if sayfa:
                p["pageToken"] = sayfa
            j = yt("playlistItems", **p)
            kimlik += [x["contentDetails"]["videoId"] for x in j["items"]
                       if x["contentDetails"].get("videoPublishedAt", "")[:4] == str(YIL)]
            sayfa = j.get("nextPageToken")
            if not sayfa:
                break
        izl = begeni = 0
        for i in range(0, len(kimlik), 50):
            for x in yt("videos", part="statistics", id=",".join(kimlik[i:i + 50]))["items"]:
                izl += int(x["statistics"].get("viewCount", 0))
                begeni += int(x["statistics"].get("likeCount", 0))
        sonuc["youtube"] = {"kanal": k["snippet"]["title"], "abone": k["statistics"].get("subscriberCount"),
                            "bu_yil_yuklenen_video": len(kimlik), "bu_videolarin_izlenmesi": izl, "begeni": begeni}
except Exception as e:
    hatalar["youtube"] = str(e)[:200]

sonuc["hatalar"] = {k: (v[:5] + [f"... toplam {len(v)}"] if isinstance(v, list) and len(v) > 5 else v) for k, v in hatalar.items()}
os.makedirs("rapor", exist_ok=True)
metin = re.sub(r"(access_token=|EAA)[A-Za-z0-9]+", "REDACTED", json.dumps(sonuc, ensure_ascii=False, indent=1))
open(f"rapor/yillik_{YIL}.json", "w", encoding="utf-8").write(metin)
print("bitti")
