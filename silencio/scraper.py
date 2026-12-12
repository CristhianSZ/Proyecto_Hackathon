"""Extrae una muestra acotada de avisos públicos de NeoAuto."""

import argparse
import json
import re
import time
from pathlib import Path
from urllib.request import Request, urlopen

SOURCE = "https://neoauto.com/venta-de-autos"


def parse_page(html):
    chunks = re.findall(r'self\.__next_f\.push\(\[1,("(?:\\.|[^"\\])*")\]\)', html)
    payload = "".join(json.loads(chunk) for chunk in chunks)
    marker = '"resultStore":'
    offset = payload.find(marker)
    if offset < 0:
        raise ValueError("No se encontró resultStore en el origen")
    source, end = json.JSONDecoder().raw_decode(payload, offset + len(marker))
    suffix = payload[end:]
    pages = re.search(r'"pageCount"\s*:\s*(\d+)', suffix)
    total = re.search(r'"total"\s*:\s*(\d+)', suffix)
    if not pages or not total or not isinstance(source.get("results"), list):
        raise ValueError("El origen no contiene resultados o paginación válida")
    result = []
    for item in source["results"]:
        price = item.get("price") or {}
        vehicle = item.get("vehicle") or {}
        result.append({"id": item.get("id"), "price": price.get("price") if price.get("viewPrice") else None,
                       "fuel": item.get("fuel"), "brand": (item.get("brand") or {}).get("name"),
                       "year": vehicle.get("modelYear"), "subcategory": item.get("typeFatherName")})
    return result, int(pages.group(1)), int(total.group(1))


def scrape(max_pages):
    if not 1 <= max_pages <= 200:
        raise ValueError("El número de páginas debe estar entre 1 y 200")
    records = []
    total_pages = 1
    page = 1
    while page <= min(max_pages, total_pages):
        request = Request(f"{SOURCE}?page={page}", headers={"User-Agent": "Mozilla/5.0", "Accept-Language": "es-PE,es;q=0.9"})
        with urlopen(request, timeout=30) as response:
            html = response.read().decode("utf-8")
        rows, total_pages, total = parse_page(html)
        records.extend(rows)
        page += 1
        if page <= min(max_pages, total_pages):
            time.sleep(0.5)
    return records, {"source": SOURCE, "pages_read": page - 1, "pages_available": total_pages, "reported_total": total}


def main():
    parser = argparse.ArgumentParser(description="Extraer una muestra de NeoAuto en JSON")
    parser.add_argument("--pages", type=int, default=3)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    records, metadata = scrape(args.pages)
    destination = Path(args.output)
    destination.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({**metadata, "rows": len(records), "output": str(destination)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
