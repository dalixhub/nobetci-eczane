"""İzmir nöbetçi eczane listesini çekip site/data/izmir.json'a yazar.

Kaynak: İzmir Büyükşehir Belediyesi açık veri API'si (herkese açık, CORS izinli).
İzmir Eczacı Odası sitesi bot korumalı olduğu için oradan çekilmiyor.
API yalnızca güncel nöbeti verir; dünün listesi önceki çalıştırmalardan korunur.
"""

import re
import sys

from common import get_json, pharmacy, write_city

API_URL = "https://openapi.izmir.bel.tr/api/ibb/nobetcieczaneler"
SOURCE_PAGE = "https://acikveri.bizizmir.com/dataset/nobetci-eczaneler"
TR_UPPER_TO_LOWER = str.maketrans("Iİ", "ıi")


def title_tr(text):
    """'BORNOVA 1' → 'Bornova', 'EŞREFPAŞA ' → 'Eşrefpaşa'."""
    text = re.sub(r"\s+\d+\s*$", "", text.strip())
    text = re.sub(r"\s+", " ", text.translate(TR_UPPER_TO_LOWER).lower())
    return re.sub(r"(^|[\s-])(\w)", lambda m: m.group(1) + m.group(2).replace("i", "İ").upper(), text)


def run():
    rows = get_json(API_URL)
    days, change_times = {}, set()
    for r in rows:
        date, _, time = r["Tarih"].partition("T")
        change_times.add(time[:5])
        lat, lng = r.get("LokasyonX"), r.get("LokasyonY")  # API'de X enlem, Y boylam
        days.setdefault(date, []).append(pharmacy(
            name=r["Adi"],
            district=title_tr(r["Bolge"]),
            address=r["Adres"],
            note=r.get("BolgeAciklama") or "",
            phone=r.get("Telefon"),
            lat=float(lat) if lat else None,
            lng=float(lng) if lng else None,
        ))
    if not days:
        raise RuntimeError("İzmir: liste boş geldi, mevcut veri korunuyor")
    nobet_degisim = change_times.pop() if len(change_times) == 1 else "08:00"
    write_city("izmir", "İzmir", SOURCE_PAGE, "İzmir Büyükşehir Belediyesi Açık Veri", nobet_degisim, days)


if __name__ == "__main__":
    try:
        run()
    except Exception as exc:
        print(f"HATA: {exc}", file=sys.stderr)
        sys.exit(1)
