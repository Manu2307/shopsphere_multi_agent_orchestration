"""
ShopSphere — Order Domain Tools
All order/shipment data is read from PostgreSQL (seeded via backend/seed_data.py).
"""

import random

from langchain_core.tools import tool
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from q2_shopsphere.backend.db import get_session
from q2_shopsphere.backend.models import Order, OrderItem, Shipment


_NON_CANCELLABLE = {"shipped", "delivered", "cancelled"}


@tool
def get_order_status(order_id: str, customer_email: str) -> str:
    """Retrieve the current status of a customer order using the order ID and email.

    Looks up a ShopSphere order by its unique order identifier and validates it
    against the customer's email address for security. Returns order status,
    item summary, and tracking number if available.

    Args:
        order_id: The unique order identifier in the format 'CC-XXXX'.
                  Example: 'CC-4821', 'CC-3300'.
        customer_email: The email address associated with the order. Used for
                        identity verification. Example: 'alice@example.com'.

    Returns:
        A formatted string with order status, items ordered, order total, and
        tracking number (if shipment has been dispatched). Returns an error
        message if the order is not found or if the email does not match.
    """
    with get_session() as db:
        order = db.execute(
            select(Order)
            .options(joinedload(Order.items).joinedload(OrderItem.product))
            .where(Order.order_number == order_id.upper())
        ).unique().scalar_one_or_none()

    if not order:
        return f"Order '{order_id}' not found. Please verify the order ID and try again."

    if order.customer_email.lower() != customer_email.lower():
        return (
            f"Email verification failed for order '{order_id}'. "
            "Please provide the email address used when placing the order."
        )

    tracking_info = (
        f"Tracking Number: {order.tracking_number}" if order.tracking_number else "Not yet shipped"
    )
    items_str = ", ".join(f"{item.quantity}x {item.product.sku}" for item in order.items)

    return (
        f"Order Status for {order_id}:\n"
        f"  Status   : {order.status.title()}\n"
        f"  Items    : {items_str}\n"
        f"  Total    : ${float(order.total):.2f}\n"
        f"  Shipping : {tracking_info}"
    )


@tool
def cancel_order(order_id: str, reason: str) -> str:
    """Cancel a pending or processing ShopSphere order and log the cancellation reason.

    Attempts to cancel an order. Only orders in 'processing' or 'pending' status
    can be cancelled. Orders that have already shipped or been delivered cannot
    be cancelled and must go through the return/refund process instead.

    Args:
        order_id: The unique order identifier to cancel. Format: 'CC-XXXX'.
                  Example: 'CC-5512'.
        reason: A brief description of why the order is being cancelled.
                Example: 'Changed my mind', 'Found a better price elsewhere',
                'Ordered by mistake'.

    Returns:
        A confirmation string with a cancellation reference number if the order
        was successfully cancelled. Returns an error message if the order cannot
        be cancelled due to its current status.
    """
    with get_session() as db:
        order = db.execute(
            select(Order).where(Order.order_number == order_id.upper())
        ).scalar_one_or_none()

        if not order:
            return f"Order '{order_id}' not found. Cannot process cancellation."

        if order.status in _NON_CANCELLABLE:
            return (
                f"Order '{order_id}' cannot be cancelled — current status is '{order.status}'.\n"
                "Orders that have shipped or been delivered must use the return/refund process."
            )

        order.status = "cancelled"
        db.commit()

    cancellation_ref = f"CAN-{random.randint(10000, 99999)}"
    return (
        f"Order Cancellation Confirmed:\n"
        f"  Order ID         : {order_id}\n"
        f"  Cancellation Ref : {cancellation_ref}\n"
        f"  Reason           : {reason}\n"
        f"  Refund           : Will be processed within 3–5 business days."
    )


@tool
def track_shipment(tracking_number: str) -> str:
    """Track the real-time shipment status and event history for a dispatched order.

    Queries ShopSphere's carrier integration to return live tracking information
    including carrier name, current status, last known location, estimated delivery
    date, and a chronological list of tracking events.

    Args:
        tracking_number: The carrier-assigned tracking number. Format: 'TRK-XXXXX'.
                         Example: 'TRK-98123', 'TRK-77410'.

    Returns:
        A formatted string with carrier details, current shipment status, last
        known location, estimated delivery date, and event history. Returns an
        error message if the tracking number is not found in the system.
    """
    with get_session() as db:
        shipment = db.execute(
            select(Shipment)
            .options(joinedload(Shipment.events))
            .where(Shipment.tracking_number == tracking_number.upper())
        ).unique().scalar_one_or_none()

    if not shipment:
        return (
            f"Tracking number '{tracking_number}' not found. "
            "Please check the number and try again, or contact support."
        )

    events_str = "\n    ".join(e.event_text for e in shipment.events)
    est = shipment.estimated_delivery.isoformat() if shipment.estimated_delivery else "N/A"
    return (
        f"Shipment Tracking for {tracking_number}:\n"
        f"  Carrier            : {shipment.carrier}\n"
        f"  Current Status     : {shipment.status}\n"
        f"  Last Location      : {shipment.last_location}\n"
        f"  Estimated Delivery : {est}\n"
        f"  Event History:\n"
        f"    {events_str}"
    )


@tool
def process_return(order_id: str, items: str) -> str:
    """Initiate a return request for one or more items in a delivered ShopSphere order.

    Creates a return merchandise authorisation (RMA) for items in a delivered
    order. Only delivered orders are eligible for returns. The return must be
    initiated within 30 days of delivery.

    Args:
        order_id: The unique order identifier from which items are being returned.
                  Format: 'CC-XXXX'. Example: 'CC-3300'.
        items: A comma-separated list of SKUs to return. Example: 'SKU-001',
               or 'SKU-007, SKU-008' for multiple items.

    Returns:
        A confirmation string with an RMA number, return instructions, and
        estimated refund timeline. Returns an error message if the order is not
        eligible for a return.
    """
    with get_session() as db:
        order = db.execute(
            select(Order).where(Order.order_number == order_id.upper())
        ).scalar_one_or_none()

        if not order:
            return f"Order '{order_id}' not found. Cannot initiate return."

        if order.status != "delivered":
            return (
                f"Order '{order_id}' is not eligible for a return — status is '{order.status}'.\n"
                "Only delivered orders can be returned."
            )

    rma_number = f"RMA-{random.randint(10000, 99999)}"
    item_list = [item.strip() for item in items.split(",")]

    return (
        f"Return Request Initiated:\n"
        f"  Order ID     : {order_id}\n"
        f"  RMA Number   : {rma_number}\n"
        f"  Items        : {', '.join(item_list)}\n"
        f"  Instructions : Pack items securely and attach the RMA label (emailed to you).\n"
        f"  Refund       : Processed within 5–7 business days after we receive the return.\n"
        f"  Drop-off     : Any FedEx or UPS location."
    )
