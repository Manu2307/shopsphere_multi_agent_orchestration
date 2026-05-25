#!/usr/bin/env python3
"""Download product images to frontend static folder (run once after fixture changes)."""

import json
import ssl
import urllib.request
from pathlib import Path

# Category-accurate images from Unsplash (verified 200 responses)
IMAGE_SOURCES = {
    "NIKE-AM90-BLK": "https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=600&fm=jpg&q=80",
    "ADIDAS-UB22-WHT": "https://images.unsplash.com/photo-1606107557195-0e29a4b5b4aa?w=600&fm=jpg&q=80",
    "NB-1080V12-BLU": "https://images.unsplash.com/photo-1460353581641-37baddab0fa2?w=600&fm=jpg&q=80",
    "ASICS-GN24-GRY": "https://images.unsplash.com/photo-1539185441755-769473a23570?w=600&fm=jpg&q=80",
    "HOKA-CLFT8-BLK": "https://images.unsplash.com/photo-1549298916-b41d501d3772?w=600&fm=jpg&q=80",
    "APPLE-AW9-GPS": "https://images.unsplash.com/photo-1434493789847-2f02dc6ca35d?w=600&fm=jpg&q=80",
    "SONY-WH1000XM5": "https://images.unsplash.com/photo-1484704849700-f032a568e944?w=600&fm=jpg&q=80",
    "AIRPODS-PRO2": "https://images.unsplash.com/photo-1572569511254-d8f925fe2cbb?w=600&fm=jpg&q=80",
    "LEVI-501-INDIGO": "https://images.unsplash.com/photo-1542272604-787c3835535d?w=600&fm=jpg&q=80",
    "TNFACE-NUPTSE": "https://images.unsplash.com/photo-1544022613-e87ca75a784a?w=600&fm=jpg&q=80",
    "PATAGONIA-BETTER": "https://images.unsplash.com/photo-1551028719-00167b16eac5?w=600&fm=jpg&q=80",
    "PUMA-SUEDE-BLK": "https://images.unsplash.com/photo-1600185365926-3a2ce3cdb9eb?w=600&fm=jpg&q=80",
}

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "frontend" / "images" / "products"
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "test_data.json"


def download(url: str, dest: Path) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    ctx = ssl.create_default_context()
    with urllib.request.urlopen(req, context=ctx, timeout=30) as resp:
        dest.write_bytes(resp.read())


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    data = json.loads(FIXTURES.read_text())
    sku_to_product = {p["sku"]: p for p in data["products"]}

    for sku, url in IMAGE_SOURCES.items():
        dest = OUT_DIR / f"{sku}.jpg"
        print(f"Downloading {sku}...")
        download(url, dest)
        if sku in sku_to_product:
            sku_to_product[sku]["image_url"] = f"/images/products/{sku}.jpg"

    FIXTURES.write_text(json.dumps(data, indent=2) + "\n")
    print(f"Done — {len(IMAGE_SOURCES)} images in {OUT_DIR}")


if __name__ == "__main__":
    main()
