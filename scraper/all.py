"""Tüm şehirleri günceller. Bir şehir hata verirse diğerleri yine çalışır, sonunda exit≠0 döner."""

import sys
import traceback

import ankara
import izmir

CITIES = [ankara, izmir]

failed = []
for city in CITIES:
    try:
        city.run()
    except Exception:
        traceback.print_exc()
        failed.append(city.__name__)

if failed:
    print(f"HATA: başarısız şehirler: {', '.join(failed)}", file=sys.stderr)
    sys.exit(1)
