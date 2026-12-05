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
TR_UPPER_TO_LOWER = str.maketrans("Iİ", "ıi")


def now():
    return datetime.now(TZ)


def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def get_text(url):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode(resp.headers.get_content_charset() or "utf-8")


def title_tr(text):
    """'BORNOVA 1' → 'Bornova', 'EŞREFPAŞA ' → 'Eşrefpaşa'."""
    text = re.sub(r"\s+\d+\s*$", "", text.strip())
    text = re.sub(r"\s+", " ", text.translate(TR_UPPER_TO_LOWER).lower())
    return re.sub(r"(^|[\s-])(\w)", lambda m: m.group(1) + m.group(2).replace("i", "İ").upper(), text)


def normalize_phone(phone):
    """'00312 557 37 98', '+90 312 557 37 98', '3125573798' → '03125573798'."""
    digits = re.sub(r"\D", "", phone or "")
    national = digits.lstrip("0")
    if len(national) == 12 and national.startswith("90"):
        national = national[2:]
    return "0" + national if len(national) == 10 else digits


def pharmacy(name, district, address, note, phone, lat, lng, approx=False):
    """approx=True: kaynakta gerçek konum yok, lat/lng ilçe merkezi gibi yaklaşık bir nokta."""
    return {
        "name": name.strip(),
        "district": district.strip(),
        "address": address.strip(),
        "note": note.strip(),
        "phone": normalize_phone(phone),
        "lat": lat,
        "lng": lng,
        "approx": approx,
    }


def write_city(slug, city, source, source_name, nobet_degisim, days):
    """days: {"YYYY-MM-DD": [pharmacy, ...]}. Mevcut dosyadaki eski günlerle birleştirir.

    Boş liste gelirse hata verir ve mevcut veriyi korur.
    """
    for date, pharmacies in days.items():
        if not pharmacies:
            raise RuntimeError(f"{city} {date}: liste boş geldi, mevcut veri korunuyor")
        missing = sum(1 for p in pharmacies if p["lat"] is None)
        approx = sum(1 for p in pharmacies if p["approx"])
        print(f"{city} {date}: {len(pharmacies)} eczane, {missing} koordinatsız, {approx} yaklaşık")

    out = DATA_DIR / f"{slug}.json"
    old = json.loads(out.read_text(encoding="utf-8")) if out.exists() else {}
    merged = {**old.get("days", {}), **days}
    merged = {d: merged[d] for d in sorted(merged)[-KEEP_DAYS:]}

    data = {
        "city": city,
        "source": source,
        "source_name": source_name,
        "nobet_degisim": nobet_degisim,
        "updated_at": now().isoformat(timespec="seconds"),
        "days": merged,
    }
    # Sadece içerik değiştiyse yaz; böylece gereksiz commit oluşmaz.
    if {**old, "updated_at": None} == {**data, "updated_at": None}:
        print(f"{city}: değişiklik yok")
        return

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{city}: yazıldı → {out}")
