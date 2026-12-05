"""İzmir nöbetçi eczane listesini çekip site/data/izmir.json'a yazar.

Kaynak: İzmir Büyükşehir Belediyesi açık veri API'si (herkese açık, CORS izinli).
İzmir Eczacı Odası sitesi bot korumalı olduğu için oradan çekilmiyor.
API yalnızca güncel nöbeti verir; dünün listesi önceki çalıştırmalardan korunur.
"""

import sys

from common import get_json, pharmacy, title_tr, write_city

API_URL = "https://openapi.izmir.bel.tr/api/ibb/nobetcieczaneler"
SOURCE_PAGE = "https://acikveri.bizizmir.com/dataset/nobetci-eczaneler-ve-eczane-listesi"


def run():
    rows = get_json(API_URL)
    days = {}
    for r in rows:
        date = r["Tarih"].partition("T")[0]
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
    write_city("izmir", "İzmir", SOURCE_PAGE, "İzmir Büyükşehir Belediyesi Açık Veri", "", days)


if __name__ == "__main__":
    try:
        run()
    except Exception as exc:
        print(f"HATA: {exc}", file=sys.stderr)
        sys.exit(1)
