#!/usr/bin/env python3
"""Yedek zamanlayıcı: GitHub'ın cron tetikleyicisi çalışmadığında paylaşımları zamanında başlatır.
~5,5 saat çalışır, her dakika kontrol eder, sonunda kendini yeniden başlatır.
Aynı dilim için son 10 dakikada GitHub'ın kendi zamanlanmış çalışması başladıysa tekrar başlatmaz."""
import datetime as dt
import json
import os
import subprocess
import time
from zoneinfo import ZoneInfo

REPO = os.environ["GITHUB_REPOSITORY"]
VIYANA = ZoneInfo("Europe/Vienna")
SURE = 5.5 * 3600
bas = time.time()


def gh(*a):
    return subprocess.run(["gh", *a], capture_output=True, text=True)


def dispatch(is_akisi, girdi=None):
    arg = ["api", "-X", "POST", f"repos/{REPO}/actions/workflows/{is_akisi}/dispatches", "-f", "ref=main"]
    for k, v in (girdi or {}).items():
        arg += ["-f", f"inputs[{k}]={v}"]
    return gh(*arg)


def son_zamanlanmis(is_akisi, dakika=10):
    r = gh("api", f"repos/{REPO}/actions/workflows/{is_akisi}/runs?per_page=5&event=schedule")
    try:
        runs = json.loads(r.stdout).get("workflow_runs", [])
    except Exception:
        return False
    simdi = dt.datetime.now(dt.timezone.utc)
    return any((simdi - dt.datetime.fromisoformat(x["created_at"].replace("Z", "+00:00"))).total_seconds() < dakika * 60
               for x in runs)


def baslat(is_akisi, **girdi):
    if son_zamanlanmis(is_akisi):
        print(f"{is_akisi} {girdi}: GitHub zaten başlattı, atlandı", flush=True)
        return
    r = dispatch(is_akisi, girdi)
    print(f"{dt.datetime.now(VIYANA):%H:%M} {is_akisi} {girdi}: {'başlatıldı' if r.returncode == 0 else r.stderr.strip()}", flush=True)


yapilan = set()
while time.time() - bas < SURE:
    v = dt.datetime.now(VIYANA)
    anahtar = v.strftime("%Y%m%d%H%M")
    if anahtar not in yapilan:
        yapilan.add(anahtar)
        s, d, g = v.hour, v.minute, v.weekday()  # pazartesi=0
        if 8 <= s <= 22 and d == 3:
            baslat("paylas.yml", dry_run="0", slot="saat")
        if 8 <= s <= 22 and d == 33:
            baslat("paylas.yml", dry_run="0", slot="bucuk")
        if 7 <= s <= 22 and d == 17:
            baslat("paylas.yml", dry_run="0", slot="video")
        if 7 <= s <= 22 and d == 27:
            baslat("reklam.yml", dry_run="0")
        if s == 19 and d == 45 and g == 6:
            baslat("paylas.yml", dry_run="0", slot="haftalik")
        if s == 19 and d == 45 and g == 2:
            baslat("paylas.yml", dry_run="0", slot="rehber")
        if s == 11 and d == 5 and g == 6:
            baslat("paylas.yml", dry_run="0", slot="ozet")
    time.sleep(20)

r = dispatch("zamanlayici.yml")
print("Kendini yeniden başlattı" if r.returncode == 0 else f"Yeniden başlatılamadı: {r.stderr}", flush=True)
