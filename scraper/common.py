"""Şehir scraper'larının ortak kısmı: zaman, temizlik ve site/data/<şehir>.json yazımı."""

import json
import re
import urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Istanbul")
DATA_DIR = Path(__file__).resolve().parent.parent / "site" / "data"
USER_AGENT = "Mozilla/5.0 (compatible; nobetci-eczane-harita/1.0)"
KEEP_DAYS = 2  # dün + bugün; nöbet sabaha kadar sürdüğü için dünün listesi de gerekir


def now():
    return datetime.now(TZ)


def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def pharmacy(name, district, address, note, phone, lat, lng):
    return {
        "name": name.strip(),
        "district": district.strip(),
        "address": address.strip(),
        "note": note.strip(),
        "phone": re.sub(r"\D", "", phone or ""),
        "lat": lat,
        "lng": lng,
    }


def write_city(slug, city, source, source_name, nobet_degisim, days):
    """days: {"YYYY-MM-DD": [pharmacy, ...]}. Mevcut dosyadaki eski günlerle birleştirir.

    Boş liste gelirse hata verir ve mevcut veriyi korur.
    """
    for date, pharmacies in days.items():
        if not pharmacies:
            raise RuntimeError(f"{city} {date}: liste boş geldi, mevcut veri korunuyor")
        missing = sum(1 for p in pharmacies if p["lat"] is None)
        print(f"{city} {date}: {len(pharmacies)} eczane, {missing} koordinatsız")

    out = DATA_DIR / f"{slug}.json"
    old = json.loads(out.read_text(encoding="utf-8")) if out.exists() else {}
    merged = {**old.get("days", {}), **days}
    merged = {d: merged[d] for d in sorted(merged)[-KEEP_DAYS:]}

    # Sadece içerik değiştiyse yaz; böylece gereksiz commit oluşmaz.
    if old.get("days") == merged and old.get("nobet_degisim") == nobet_degisim:
        print(f"{city}: değişiklik yok")
        return

    data = {
        "city": city,
        "source": source,
        "source_name": source_name,
        "nobet_degisim": nobet_degisim,
        "updated_at": now().isoformat(timespec="seconds"),
        "days": merged,
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{city}: yazıldı → {out}")
