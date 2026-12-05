"""Ankara Eczacı Odası nöbetçi eczane listesini çekip site/data/ankara.json'a yazar.

Kaynak: https://www.aeo.org.tr/getPharmacies/YYYY-MM-DD (sitenin kendi JSON uç noktası).
Her kayıttaki "Yol Tarifi" linkinde koordinat hazır geliyor.
"""

import html
import re
import sys
from datetime import timedelta

from common import get_json, now, pharmacy, write_city

SOURCE_URL = "https://www.aeo.org.tr/getPharmacies/{date}"
SOURCE_PAGE = "https://www.aeo.org.tr/nobetci-eczaneler"
NOBET_DEGISIM = "08:30"  # kaynakta yazmıyor; varsayım

BOX_RE = re.compile(r'<div class="inline-box"(.*?)(?=<div class="inline-box"|\Z)', re.S)
ATTR_RE = re.compile(r'data-(name|district)="([^"]*)"')
TITLE_RE = re.compile(r"<h4>(.*?)</h4>", re.S)
PARA_RE = re.compile(r"<p>(.*?)</p>", re.S)
PHONE_RE = re.compile(r"<span>(.*?)</span>", re.S)
COORD_RE = re.compile(r"query=(-?\d+(?:\.\d+)?),(-?\d+(?:\.\d+)?)")
TAG_RE = re.compile(r"<[^>]+>")


def clean(text):
    text = html.unescape(TAG_RE.sub(" ", text))
    return re.sub(r"\s+", " ", text).strip()


def fetch(date):
    payload = get_json(SOURCE_URL.format(date=date))
    if payload.get("status") != "success":
        raise RuntimeError(f"Ankara {date}: beklenmeyen yanıt durumu {payload.get('status')!r}")
    return payload["html"]


def parse(markup):
    pharmacies = []
    for box in BOX_RE.findall(markup):
        attrs = dict(ATTR_RE.findall(box))
        title = TITLE_RE.search(box)
        para = PARA_RE.search(box)
        coord = COORD_RE.search(box)

        address, note, phone = "", "", ""
        if para:
            body = para.group(1)
            phone_match = PHONE_RE.search(body)
            if phone_match:
                phone = phone_match.group(1)
                body = body[: phone_match.start()]
            address, _, note = body.partition("<br>")
            address, note = clean(address), clean(note)

        district = clean(attrs.get("district", ""))
        if district.lower().startswith("ilcesi belirlenmemis"):
            district = "Diğer"

        pharmacies.append(pharmacy(
            name=clean(title.group(1)) if title else clean(attrs.get("name", "")),
            district=district,
            address=address,
            note=note,
            phone=phone,
            lat=float(coord.group(1)) if coord else None,
            lng=float(coord.group(2)) if coord else None,
        ))
    return pharmacies


def run():
    today = now()
    dates = [(today - timedelta(days=1)).date().isoformat(), today.date().isoformat()]
    days = {date: parse(fetch(date)) for date in dates}
    write_city("ankara", "Ankara", SOURCE_PAGE, "Ankara Eczacı Odası", NOBET_DEGISIM, days)


if __name__ == "__main__":
    try:
        run()
    except Exception as exc:
        print(f"HATA: {exc}", file=sys.stderr)
        sys.exit(1)
