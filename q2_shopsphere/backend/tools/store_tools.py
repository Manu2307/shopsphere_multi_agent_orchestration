"""
ShopSphere — Store Hours Tool
Store data is read from PostgreSQL (seeded via backend/seed_data.py).
"""

from langchain_core.tools import tool
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from q2_shopsphere.backend.db import get_session
from q2_shopsphere.backend.models import Store


@tool
def get_store_hours(location: str) -> str:
    """Retrieve the operating hours and contact details for a ShopSphere retail store.

    Returns the full weekly schedule, physical address, and phone number for the
    requested store location. Useful when customers need to know when a store
    opens, closes, or has extended weekend hours.

    Args:
        location: The city or store location name. Supported values include
                  'New York', 'Los Angeles', 'Chicago'. Case-insensitive.
                  Partial matches are also accepted (e.g. 'new york' or 'LA').

    Returns:
        A formatted string containing the store address, phone number, and the
        complete weekly operating hours. Returns a 'location not found' message
        with a list of supported locations if the input does not match any store.
    """
    location_lower = location.lower().strip().replace(" ", "_")

    with get_session() as db:
        store = db.execute(
            select(Store).options(joinedload(Store.hours)).where(Store.slug == location_lower)
        ).unique().scalar_one_or_none()

        if store is None:
            stores = db.execute(select(Store).options(joinedload(Store.hours))).scalars().unique().all()
            for s in stores:
                if location_lower in s.slug or s.slug in location_lower:
                    store = s
                    break
                if location_lower.replace("_", " ") in s.name.lower():
                    store = s
                    break

        if store is None:
            available = db.execute(select(Store.name)).scalars().all()
            return (
                f"Store location '{location}' not found.\n"
                f"Available locations: {', '.join(available)}"
            )

        hours_lines = "\n".join(
            f"    {h.day_name:<12}: {h.hours_text}" for h in sorted(store.hours, key=lambda x: x.day_name)
        )

    return (
        f"ShopSphere Store — {store.name}\n"
        f"  Address : {store.address}\n"
        f"  Phone   : {store.phone}\n"
        f"  Hours:\n{hours_lines}"
    )
