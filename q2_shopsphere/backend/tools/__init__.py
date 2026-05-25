"""
ShopSphere — Tools Package (Backend)
Exports all tool modules for easy import.
"""

from q2_shopsphere.backend.tools.product_tools import (
    search_products,
    get_product_details,
    check_inventory,
    get_recommendations,
    check_coupon,
    apply_coupon,
)
from q2_shopsphere.backend.tools.order_tools import (
    get_order_status,
    cancel_order,
    track_shipment,
    process_return,
)
from q2_shopsphere.backend.tools.store_tools import get_store_hours

__all__ = [
    # Product tools
    "search_products",
    "get_product_details",
    "check_inventory",
    "get_recommendations",
    "check_coupon",
    "apply_coupon",
    # Order tools
    "get_order_status",
    "cancel_order",
    "track_shipment",
    "process_return",
    # Store tools
    "get_store_hours",
]
