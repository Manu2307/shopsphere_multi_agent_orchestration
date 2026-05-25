"""
Update product image_url values in PostgreSQL from fixtures/product_images.json.
"""

import json
from pathlib import Path

from sqlalchemy import select

from q2_shopsphere.backend.database import SessionLocal
from q2_shopsphere.backend.models import Product

_IMAGES_PATH = Path(__file__).parent / "fixtures" / "product_images.json"


def update_product_images_in_db() -> int:
    with _IMAGES_PATH.open(encoding="utf-8") as f:
        images_by_sku = json.load(f)

    db = SessionLocal()
    try:
        updated = 0
        for sku, url in images_by_sku.items():
            product = db.execute(select(Product).where(Product.sku == sku)).scalar_one_or_none()
            if product is None:
                print(f"[Images] ⚠ SKU not found: {sku}")
                continue
            product.image_url = url
            updated += 1
        db.commit()
        return updated
    finally:
        db.close()


if __name__ == "__main__":
    count = update_product_images_in_db()
    print(f"[Images] ✓ Updated {count} product image URLs in PostgreSQL")
