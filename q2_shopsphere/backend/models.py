"""
ShopSphere — SQLAlchemy ORM models
====================================
Relational schema for auth, catalog, stores, inventory, orders, and shipments.
"""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from q2_shopsphere.backend.database import Base


class UUIDPrimaryKeyMixin:
    """UUID primary key used by all ShopSphere tables."""

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------
class User(UUIDPrimaryKeyMixin, Base):
    """Registered user account (login / register)."""

    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    customer_ref: Mapped[Optional[str]] = mapped_column(
        String(32),
        unique=True,
        nullable=True,
        index=True,
        doc="Legacy recommendation id e.g. user_001",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    orders: Mapped[List["Order"]] = relationship(back_populates="user")

    def __repr__(self) -> str:
        return f"<User id={self.id} email={self.email!r}>"


# ---------------------------------------------------------------------------
# Catalog
# ---------------------------------------------------------------------------
class Category(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "categories"

    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)

    products: Mapped[List["Product"]] = relationship(back_populates="category")


class Product(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "products"

    sku: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    category_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("categories.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    brand: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    stock: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    image_url: Mapped[str] = mapped_column(
        String(512),
        nullable=False,
        doc="Public URL or site-relative path to the product image (not binary blob)",
    )

    category: Mapped["Category"] = relationship(back_populates="products")
    inventory_rows: Mapped[List["Inventory"]] = relationship(back_populates="product")
    order_items: Mapped[List["OrderItem"]] = relationship(back_populates="product")
    recommendations: Mapped[List["UserRecommendation"]] = relationship(
        back_populates="product"
    )


class Coupon(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "coupons"

    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    discount_pct: Mapped[int] = mapped_column(Integer, nullable=False)
    min_cart: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=0)
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)


# ---------------------------------------------------------------------------
# Stores & inventory
# ---------------------------------------------------------------------------
class Store(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "stores"

    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    address: Mapped[str] = mapped_column(String(512), nullable=False)
    phone: Mapped[str] = mapped_column(String(32), nullable=False)

    hours: Mapped[List["StoreHour"]] = relationship(
        back_populates="store", cascade="all, delete-orphan"
    )
    inventory_rows: Mapped[List["Inventory"]] = relationship(back_populates="store")


class StoreHour(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "store_hours"
    __table_args__ = (UniqueConstraint("store_id", "day_name", name="uq_store_hours_store_day"),)

    store_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    day_name: Mapped[str] = mapped_column(String(16), nullable=False)
    hours_text: Mapped[str] = mapped_column(String(64), nullable=False)

    store: Mapped["Store"] = relationship(back_populates="hours")


class Inventory(Base):
    """Per-store stock levels (no separate UUID — composite natural key)."""

    __tablename__ = "inventory"
    __table_args__ = (UniqueConstraint("store_id", "product_id", name="uq_inventory_store_product"),)

    store_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"),
        primary_key=True,
    )
    product_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"),
        primary_key=True,
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    store: Mapped["Store"] = relationship(back_populates="inventory_rows")
    product: Mapped["Product"] = relationship(back_populates="inventory_rows")


# ---------------------------------------------------------------------------
# Recommendations (legacy customer_ref from agent tools)
# ---------------------------------------------------------------------------
class UserRecommendation(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "user_recommendations"
    __table_args__ = (
        UniqueConstraint("customer_ref", "product_id", name="uq_recommendations_customer_product"),
    )

    customer_ref: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    product_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    product: Mapped["Product"] = relationship(back_populates="recommendations")


# ---------------------------------------------------------------------------
# Orders & fulfillment
# ---------------------------------------------------------------------------
class Order(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "orders"

    order_number: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    customer_email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    total: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    tracking_number: Mapped[Optional[str]] = mapped_column(String(32), nullable=True, index=True)

    user: Mapped[Optional["User"]] = relationship(back_populates="orders")
    items: Mapped[List["OrderItem"]] = relationship(
        back_populates="order", cascade="all, delete-orphan"
    )
    shipment: Mapped[Optional["Shipment"]] = relationship(
        back_populates="order", uselist=False, cascade="all, delete-orphan"
    )


class OrderItem(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "order_items"
    __table_args__ = (UniqueConstraint("order_id", "product_id", name="uq_order_items_order_product"),)

    order_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("orders.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    product_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("products.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)

    order: Mapped["Order"] = relationship(back_populates="items")
    product: Mapped["Product"] = relationship(back_populates="order_items")


class Shipment(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "shipments"

    tracking_number: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    order_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("orders.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    carrier: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    last_location: Mapped[str] = mapped_column(String(255), nullable=False)
    estimated_delivery: Mapped[Optional[date]] = mapped_column(Date, nullable=True)

    order: Mapped["Order"] = relationship(back_populates="shipment")
    events: Mapped[List["ShipmentEvent"]] = relationship(
        back_populates="shipment",
        cascade="all, delete-orphan",
        order_by="ShipmentEvent.sequence",
    )


class ShipmentEvent(UUIDPrimaryKeyMixin, Base):
    __tablename__ = "shipment_events"
    __table_args__ = (UniqueConstraint("shipment_id", "sequence", name="uq_shipment_events_shipment_seq"),)

    shipment_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("shipments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    event_text: Mapped[str] = mapped_column(Text, nullable=False)

    shipment: Mapped["Shipment"] = relationship(back_populates="events")
