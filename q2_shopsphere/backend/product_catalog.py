"""Helpers to resolve product records for chat UI rendering."""

import re
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from q2_shopsphere.backend.models import Product

_SKU_PATTERN = re.compile(r"\b[A-Z][A-Z0-9]+-[A-Z0-9]+-[A-Z0-9]+\b|\bSKU-\d{3}\b", re.IGNORECASE)
_PRODUCT_LISTING_TOOLS = frozenset(
    {
        "search_products",
        "list_products",
        "get_product_details",
        "get_recommendations",
    }
)


def _product_to_dict(product: Product) -> dict:
    return {
        "sku": product.sku,
        "name": product.name,
        "category": product.category.name,
        "brand": product.brand,
        "price": float(product.price),
        "stock": product.stock,
        "image_url": product.image_url,
    }


def products_by_skus(db: Session, skus: List[str]) -> List[dict]:
    """Load products for the given SKUs, preserving order and deduplicating."""
    if not skus:
        return []
    normalized = []
    seen = set()
    for sku in skus:
        key = sku.upper()
        if key not in seen:
            seen.add(key)
            normalized.append(key)

    rows = db.execute(
        select(Product)
        .options(joinedload(Product.category))
        .where(Product.sku.in_(normalized))
    ).scalars().unique().all()
    by_sku = {p.sku: p for p in rows}
    return [_product_to_dict(by_sku[sku]) for sku in normalized if sku in by_sku]


def products_from_tool_observations(db: Session, tools_used: list) -> List[dict]:
    """
    Build product rows for the chat UI from product-tool results.

    - list_products → full catalog from DB (observation may be truncated in logs)
    - search_products / others → SKUs parsed from tool observation text
    """
    results: List[dict] = []
    seen_skus: set[str] = set()

    for step in tools_used:
        tool = step.get("tool")
        if tool not in _PRODUCT_LISTING_TOOLS:
            continue

        if tool == "list_products":
            for row in all_products(db):
                if row["sku"] not in seen_skus:
                    seen_skus.add(row["sku"])
                    results.append(row)
            continue

        observation = step.get("observation", "") or ""
        # Prefer explicit SKUS line from catalog summary tool output
        skus_match = re.search(r"^SKUS:\s*(.+)$", observation, re.MULTILINE | re.IGNORECASE)
        if skus_match:
            for sku in re.split(r",\s*", skus_match.group(1).strip()):
                key = sku.strip().upper()
                if key and key not in seen_skus:
                    seen_skus.add(key)
            continue

        for match in _SKU_PATTERN.findall(observation):
            sku = match.upper()
            if sku not in seen_skus:
                seen_skus.add(sku)

    if seen_skus:
        parsed = products_by_skus(db, list(seen_skus))
        # Preserve append order: list_products rows first, then search results
        existing = {r["sku"] for r in results}
        for row in parsed:
            if row["sku"] not in existing:
                results.append(row)

    return results


def all_products(db: Session, category: Optional[str] = None) -> List[dict]:
    """Return all products, optionally filtered by category name/slug substring."""
    products = db.execute(
        select(Product).options(joinedload(Product.category)).order_by(Product.sku)
    ).scalars().unique().all()

    if category:
        cat_lower = category.lower()
        products = [
            p
            for p in products
            if cat_lower in p.category.name.lower() or cat_lower in p.category.slug.lower()
        ]

    return [_product_to_dict(p) for p in products]
