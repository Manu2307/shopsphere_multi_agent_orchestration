"""
ShopSphere — Database seed
==========================
Loads test data from fixtures/test_data.json into PostgreSQL.
Runtime code reads only from the database — not from in-memory dicts.
"""

import argparse
import json
from datetime import date
from decimal import Decimal
from pathlib import Path

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from q2_shopsphere.backend.database import SessionLocal
from q2_shopsphere.backend.models import (
    Category,
    Coupon,
    Inventory,
    Order,
    OrderItem,
    Product,
    Shipment,
    ShipmentEvent,
    Store,
    StoreHour,
    UserRecommendation,
)

_FIXTURES_PATH = Path(__file__).parent / "fixtures" / "test_data.json"


def load_fixtures() -> dict:
    """Load seed definitions from JSON (used only at seed time)."""
    with _FIXTURES_PATH.open(encoding="utf-8") as f:
        return json.load(f)


def _category_slug(name: str) -> str:
    return name.lower().replace(" ", "-")


def clear_application_data(db: Session) -> None:
    """Remove all catalog/order/store test data (keeps registered users)."""
    db.execute(delete(ShipmentEvent))
    db.execute(delete(Shipment))
    db.execute(delete(OrderItem))
    db.execute(delete(Order))
    db.execute(delete(UserRecommendation))
    db.execute(delete(Inventory))
    db.execute(delete(StoreHour))
    db.execute(delete(Store))
    db.execute(delete(Product))
    db.execute(delete(Category))
    db.execute(delete(Coupon))
    db.commit()


def seed_database(db: Session, *, force: bool = False) -> bool:
    """
    Populate application tables from fixtures/test_data.json.

    Returns True if seed ran, False if data already present and force=False.
    """
    has_products = db.execute(select(func.count()).select_from(Product)).scalar_one() > 0
    if has_products and not force:
        return False

    if force and has_products:
        clear_application_data(db)

    data = load_fixtures()

    # Categories
    category_by_slug: dict[str, Category] = {}
    for row in data["products"]:
        slug = _category_slug(row["category"])
        if slug not in category_by_slug:
            category_by_slug[slug] = Category(slug=slug, name=row["category"])
            db.add(category_by_slug[slug])
    db.flush()

    # Products (with image_url from fixture)
    product_by_sku: dict[str, Product] = {}
    for row in data["products"]:
        cat = category_by_slug[_category_slug(row["category"])]
        product = Product(
            sku=row["sku"],
            name=row["name"],
            category_id=cat.id,
            price=Decimal(str(row["price"])),
            brand=row["brand"],
            stock=row["stock"],
            image_url=row["image_url"],
        )
        db.add(product)
        product_by_sku[row["sku"]] = product
    db.flush()

    # Coupons
    for coupon in data["coupons"]:
        db.add(
            Coupon(
                code=coupon["code"],
                discount_pct=coupon["discount_pct"],
                min_cart=Decimal(str(coupon["min_cart"])),
                description=coupon["description"],
                is_active=True,
            )
        )

    # Stores & hours
    store_by_slug: dict[str, Store] = {}
    for store_data in data["stores"]:
        store = Store(
            slug=store_data["slug"],
            name=store_data["name"],
            address=store_data["address"],
            phone=store_data["phone"],
        )
        db.add(store)
        store_by_slug[store_data["slug"]] = store
        db.flush()
        for day, hours_text in store_data["hours"].items():
            db.add(StoreHour(store_id=store.id, day_name=day, hours_text=hours_text))

    # Per-store inventory
    for location_slug, sku_map in data["inventory_by_store"].items():
        store = store_by_slug[location_slug]
        for sku, qty in sku_map.items():
            db.add(
                Inventory(
                    store_id=store.id,
                    product_id=product_by_sku[sku].id,
                    quantity=qty,
                )
            )

    # Recommendations
    for customer_ref, skus in data["recommendations"].items():
        for position, sku in enumerate(skus):
            db.add(
                UserRecommendation(
                    customer_ref=customer_ref,
                    product_id=product_by_sku[sku].id,
                    position=position,
                )
            )

    shipments_data = data["shipments"]

    # Orders, items, shipments
    for order_data in data["orders"]:
        order = Order(
            order_number=order_data["order_number"],
            customer_email=order_data["customer_email"].lower(),
            status=order_data["status"],
            total=Decimal(str(order_data["total"])),
            tracking_number=order_data.get("tracking_number"),
        )
        db.add(order)
        db.flush()

        for item in order_data["items"]:
            db.add(
                OrderItem(
                    order_id=order.id,
                    product_id=product_by_sku[item["sku"]].id,
                    quantity=item["qty"],
                )
            )

        tracking = order_data.get("tracking_number")
        if tracking and tracking in shipments_data:
            ship_data = shipments_data[tracking]
            est = ship_data.get("estimated_delivery")
            estimated_delivery = date.fromisoformat(est) if est else None
            shipment = Shipment(
                tracking_number=tracking,
                order_id=order.id,
                carrier=ship_data["carrier"],
                status=ship_data["status"],
                last_location=ship_data["last_location"],
                estimated_delivery=estimated_delivery,
            )
            db.add(shipment)
            db.flush()
            for seq, event_text in enumerate(ship_data["events"]):
                db.add(
                    ShipmentEvent(
                        shipment_id=shipment.id,
                        sequence=seq,
                        event_text=event_text,
                    )
                )

    db.commit()
    return True


def run_seed(*, force: bool = False) -> None:
    db = SessionLocal()
    try:
        seeded = seed_database(db, force=force)
        if seeded:
            print("[Seed] ✓ Test data loaded into PostgreSQL from fixtures/test_data.json")
        else:
            print("[Seed] Data already present — skipped (use --force to reseed)")
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed ShopSphere PostgreSQL test data")
    parser.add_argument(
        "--force",
        action="store_true",
        help="Clear existing catalog/order data and reseed from fixtures",
    )
    args = parser.parse_args()
    run_seed(force=args.force)
