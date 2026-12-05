"""Gaziantep Eczacı Odası nöbetçi eczane listesini çekip site/data/gaziantep.json'a yazar.

Kaynak: https://www.gaziantepeo.org.tr/nobetci-eczaneler/filtrele?tarih=GG.AA.YYYY&bolge=all
Sayfada iki parça var: bölge başlıklı bir tablo (ad, adres, telefon) ve haritası için
koordinatlı bir JS dizisi. İkisinin sırası farklı ve aynı adlı eczaneler olabildiği için
telefonla (yoksa adla) eşleştirilir. Oda Kilis'i de kapsar.

Konumu girilmemiş eczanelere kaynak şehir merkezinde sabit bir nokta koyuyor. Bu nokta ve
birden fazla eczanede tekrar eden koordinatlar geçersiz sayılır; o eczaneler ilçe merkezine
"yaklaşık" olarak yerleştirilir.
"""

import html
import re
import sys
from collections import Counter
from datetime import timedelta

from common import get_text, now, pharmacy, title_tr, write_city

SOURCE_URL = "https://www.gaziantepeo.org.tr/nobetci-eczaneler/filtrele?tarih={date}&bolge=all"
SOURCE_PAGE = "https://www.gaziantepeo.org.tr/nobetci-eczaneler"
NOBET_DEGISIM = "08:30"  # kaynakta yazmıyor; varsayım
PLACEHOLDER = (37.06675232813354, 37.38321304321289)

# Yaklaşık konum için ilçe merkezleri (Gaziantep ve Kilis)
DISTRICT_CENTERS = {
    "Şahinbey": (37.0595, 37.3825),
    "Şehitkamil": (37.0800, 37.3600),
    "Nizip": (37.0097, 37.7947),
    "Oğuzeli": (36.9650, 37.5110),
    "Yavuzeli": (37.3186, 37.5658),
    "İslahiye": (37.0256, 36.6311),
    "Araban": (37.4253, 37.6886),
    "Nurdağı": (37.1772, 36.7378),
    "Karkamış": (36.8353, 38.0003),
    "Kilis Merkez": (36.7184, 37.1212),
    "Musabeyli": (36.8869, 36.9178),
    "Elbeyli": (36.6747, 37.4694),
}

TABLE_RE = re.compile(r"<table.*?</table>", re.S)
ROW_RE = re.compile(r"<tr>(.*?)</tr>", re.S)
HEAD_RE = re.compile(r'class="ilce-baslik">([^<]*)')
CELL_RE = re.compile(r"<td>(.*?)</td>", re.S)
PHONE_RE = re.compile(r"Telefon\s*:\s*([\d\s]+)")
MARKER_RE = re.compile(r"\['<h4>(.*?)</h4>(.*?)',\s*(-?[\d.]+),\s*(-?[\d.]+),\s*\d+\]", re.S)
TITLE_DATE_RE = re.compile(r"(\d{2}\.\d{2}\.\d{4}) \S+ günü nöbetçi eczaneler")
TAG_RE = re.compile(r"<[^>]+>")


def clean(text):
    text = html.unescape(TAG_RE.sub(" ", text))
    return re.sub(r"\s+", " ", text).strip()


def digits(text):
    return re.sub(r"\D", "", text or "")


def name_key(text):
    return re.sub(r"\W", "", clean(text))


def parse(markup):
    markers = MARKER_RE.findall(markup)
    counts = Counter((float(lat), float(lng)) for _, _, lat, lng in markers)
    by_phone, by_name = {}, {}
    for name, info, lat, lng in markers:
        coord = (float(lat), float(lng))
        if coord == PLACEHOLDER or counts[coord] > 1:
            coord = None
        phone = PHONE_RE.search(clean(info))
        if phone and digits(phone.group(1)):
            by_phone[digits(phone.group(1))] = coord
        by_name.setdefault(name_key(name), []).append(coord)

    table = TABLE_RE.search(markup)
    if not table:
        return []

    pharmacies, district = [], ""
    for row in ROW_RE.findall(table.group(0)):
        head = HEAD_RE.search(row)
        if head:
            district = title_tr(head.group(1).replace("NÖBETÇİ ECZANELER", ""))
            continue
        cells = CELL_RE.findall(row)
        if len(cells) < 2:
            continue

        name = clean(cells[0])
        address_html, _, rest = cells[1].partition("<br")
        address = re.sub(r"\s*/\s*$", "", clean(re.sub(r"<b>.*?</b>", "", address_html)))
        phone_match = PHONE_RE.search(clean(rest))
        phone = digits(phone_match.group(1)) if phone_match else ""

        if phone and phone in by_phone:
            coord = by_phone[phone]
        elif len(by_name.get(name_key(name), [])) == 1:
            coord = by_name[name_key(name)][0]
        else:
            coord = None
        approx = coord is None and district in DISTRICT_CENTERS
        if approx:
            coord = DISTRICT_CENTERS[district]

        pharmacies.append(pharmacy(
            name=name,
            district=district,
            address=address,
            note="",
            phone=phone,
            lat=coord[0] if coord else None,
            lng=coord[1] if coord else None,
            approx=approx,
        ))
    return pharmacies


def fetch(day):
    date = day.strftime("%d.%m.%Y")
    markup = get_text(SOURCE_URL.format(date=date))
    shown = TITLE_DATE_RE.search(markup)
    if not shown or shown.group(1) != date:
        raise RuntimeError(f"Gaziantep {date}: sayfa beklenen tarihi göstermiyor ({shown and shown.group(1)})")
    return parse(markup)


def run():
    today = now().date()
    days = {d.isoformat(): fetch(d) for d in (today - timedelta(days=1), today)}
    write_city("gaziantep", "Gaziantep", SOURCE_PAGE, "Gaziantep Eczacı Odası", NOBET_DEGISIM, days)


if __name__ == "__main__":
    try:
        run()
    except Exception as exc:
        print(f"HATA: {exc}", file=sys.stderr)
        sys.exit(1)
