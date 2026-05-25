"""
ShopSphere — Product Domain Tools
All catalog data is read from PostgreSQL (seeded via backend/seed_data.py).
"""

from typing import Optional

from langchain_core.tools import tool
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from q2_shopsphere.backend.db import get_session
from q2_shopsphere.backend.models import Coupon, Inventory, Product, Store, UserRecommendation

_LIST_ALL_QUERIES = frozenset(
    {"", "all", "*", "catalog", "products", "product", "everything", "list", "stock", "inventory"}
)


def _format_product_lines(products: list, header: str) -> str:
    """Detailed single-product or legacy text listing (not used for catalog browse)."""
    if not products:
        return header + "\nNo products found."
    lines = [header]
    for p in products:
        stock_label = "In Stock" if p.stock > 0 else "Out of Stock"
        lines.append(
            f"  • [{p.sku}] {p.name} | {p.category.name} | ${float(p.price):.2f} | "
            f"Brand: {p.brand} | {stock_label} ({p.stock} units)"
        )
    return "\n".join(lines)


def _format_catalog_summary(products: list, header: str) -> str:
    """Short tool result for browse/search — UI renders product cards separately."""
    if not products:
        return header + "No products found."
    skus = ", ".join(p.sku for p in products)
    return (
        f"{header}{len(products)} product(s) matched. "
        "Product cards (image, name, price) are shown in the chat UI — "
        "reply with a brief intro only; do not list each product in text.\n"
        f"SKUS: {skus}"
    )


@tool
def list_products(category: Optional[str] = None) -> str:
    """List all products in the ShopSphere catalog with images and stock levels.

    Use this when the customer asks to see all products, browse the catalog,
    or asks what is in stock without a specific search keyword.

    Args:
        category: Optional category filter ('sneakers', 'running shoes',
                  'electronics', 'clothing'). Pass None to list every product.

    Returns:
        A formatted list of all matching products including image URLs.
    """
    with get_session() as db:
        stmt = select(Product).options(joinedload(Product.category)).order_by(Product.sku)
        products = db.execute(stmt).scalars().unique().all()

        if category:
            cat_lower = category.lower()
            products = [
                p
                for p in products
                if cat_lower in p.category.name.lower() or cat_lower in p.category.slug.lower()
            ]

    header = "Catalog"
    if category:
        header += f" (category: {category})"
    header += " — "
    return _format_catalog_summary(products, header)


@tool
def search_products(query: str, category: Optional[str] = None, max_price: Optional[float] = None) -> str:
    """Search for products in the ShopSphere catalog by keyword, category, and price.

    Performs a keyword search across product names and brands. Optionally filters
    results by product category and/or an upper price limit. Returns a formatted
    list of matching products with their SKU, price, and stock status.

    Args:
        query: Keyword or phrase to search in product names and brand names.
               Example: 'running shoes', 'Nike', 'wireless headphones'.
        category: Optional product category filter. Supported values include
                  'sneakers', 'running shoes', 'electronics', 'clothing'.
                  Pass None to search across all categories.
        max_price: Optional maximum price in USD. Only products at or below this
                   price will be returned. Pass None for no price restriction.

    Returns:
        A formatted string listing matching products with SKU, name, category,
        price, brand, and current stock count. Returns a 'no products found'
        message if no items match the given criteria.
    """
    query_lower = query.lower().strip()
    if query_lower in _LIST_ALL_QUERIES:
        return list_products.invoke({"category": category})

    with get_session() as db:
        products = db.execute(
            select(Product).options(joinedload(Product.category))
        ).scalars().unique().all()

        results = []
        for product in products:
            name_match = (
                query_lower in product.name.lower()
                or query_lower in product.brand.lower()
                or query_lower in product.category.name.lower()
            )
            category_match = (category is None) or (category.lower() in product.category.name.lower())
            price_match = (max_price is None) or (float(product.price) <= max_price)

            if name_match and category_match and price_match:
                results.append(product)

    if not results:
        return (
            f"No products found for query='{query}'"
            + (f", category='{category}'" if category else "")
            + (f", max_price=${max_price}" if max_price else "")
            + ". Try broadening your search criteria."
        )

    return _format_catalog_summary(results, "Search — ")


@tool
def get_product_details(sku: str) -> str:
    """Retrieve detailed information about a specific product by its SKU.

    Looks up a product in the ShopSphere catalog using its unique Stock Keeping
    Unit (SKU) identifier and returns all available metadata, including name,
    category, price, brand, and stock level.

    Args:
        sku: The unique product identifier in the format 'SKU-XXX' where XXX
             is a zero-padded three-digit number. Example: 'SKU-001', 'SKU-010'.

    Returns:
        A formatted string with full product details if the SKU exists.
        Returns an error message if the SKU is not found in the catalog.
    """
    with get_session() as db:
        product = db.execute(
            select(Product).options(joinedload(Product.category)).where(Product.sku == sku.upper())
        ).scalar_one_or_none()

    if not product:
        return f"Product SKU '{sku}' not found. Please verify the SKU and try again."

    stock_label = "In Stock" if product.stock > 0 else "Out of Stock"
    return (
        f"Product Details for {product.sku}:\n"
        f"  Name     : {product.name}\n"
        f"  Category : {product.category.name}\n"
        f"  Brand    : {product.brand}\n"
        f"  Price    : ${float(product.price):.2f} USD\n"
        f"  Stock    : {stock_label} ({product.stock} units available)"
    )


@tool
def check_inventory(sku: str, location: str) -> str:
    """Check the inventory level for a specific product at a given store location.

    Queries the ShopSphere warehouse management system to return the current
    stock count of a product at a specific retail or fulfilment location.

    Args:
        sku: The product SKU to check. Example: 'SKU-001'.
        location: The store or warehouse location name. Supported values include
                  'new_york', 'los_angeles', 'chicago'. Case-insensitive.

    Returns:
        A string describing the stock quantity at the specified location.
        Returns a message indicating the product or location was not found
        if either identifier is invalid.
    """
    location_slug = location.lower().replace(" ", "_")

    with get_session() as db:
        store = db.execute(select(Store).where(Store.slug == location_slug)).scalar_one_or_none()
        if store is None:
            available = db.execute(select(Store.slug)).scalars().all()
            return (
                f"Location '{location}' not found. Available locations: "
                + ", ".join(available)
            )

        product = db.execute(select(Product).where(Product.sku == sku.upper())).scalar_one_or_none()
        product_name = product.name if product else sku

        if product is None:
            return f"Product SKU '{sku}' not found."

        inv = db.execute(
            select(Inventory).where(
                Inventory.store_id == store.id,
                Inventory.product_id == product.id,
            )
        ).scalar_one_or_none()
        stock = inv.quantity if inv else 0

    if stock == 0:
        return f"'{product_name}' is currently OUT OF STOCK at {location}."
    return f"'{product_name}' has {stock} unit(s) in stock at {location}."


@tool
def get_recommendations(user_id: str) -> str:
    """Fetch personalized product recommendations for a registered ShopSphere user.

    Uses ShopSphere's recommendation engine (based on purchase history and
    browsing behaviour) to surface the top products curated for a given user.

    Args:
        user_id: The unique identifier for the registered customer. Format:
                 'user_XXX' where XXX is a zero-padded three-digit number.
                 Example: 'user_001', 'user_002'.

    Returns:
        A formatted string listing recommended products with their name and price.
        Returns a 'no recommendations' message if the user ID is not recognised.
    """
    customer_ref = user_id.lower()

    with get_session() as db:
        rows = db.execute(
            select(UserRecommendation, Product)
            .join(Product, UserRecommendation.product_id == Product.id)
            .options(joinedload(Product.category))
            .where(UserRecommendation.customer_ref == customer_ref)
            .order_by(UserRecommendation.position)
        ).all()

    if not rows:
        return (
            f"No personalised recommendations found for user '{user_id}'. "
            "This may be a new account with no browsing or purchase history."
        )

    lines = [f"Top recommendations for {user_id}:\n"]
    for _rec, product in rows:
        cat_name = product.category.name if product.category else ""
        lines.append(
            f"  • {product.name} — ${float(product.price):.2f} ({cat_name})"
        )

    return "\n".join(lines)


def _invalid_coupon_message(code: str) -> str:
    return (
        f"Coupon code '{code}' is invalid or has expired. "
        "Please double-check the code and try again."
    )


def _lookup_active_coupon(code: str):
    code_upper = code.upper()
    with get_session() as db:
        return db.execute(
            select(Coupon).where(Coupon.code == code_upper, Coupon.is_active.is_(True))
        ).scalar_one_or_none()


@tool
def check_coupon(code: str, cart_total: Optional[float] = None) -> str:
    """Check whether a coupon code is valid and currently active.

    Use this when the customer asks if a code is available, applicable, or valid,
    including before they provide a cart total. Does not apply the discount.

    Args:
        code: The promotional coupon code to validate (case-insensitive).
        cart_total: Optional cart subtotal in USD. When provided, also checks
                    minimum-cart rules and estimates the discount.

    Returns:
        Whether the code is active, its terms, and (if cart_total given)
        applicability for that cart. Never lists other promotion codes.
    """
    coupon = _lookup_active_coupon(code)
    if not coupon:
        return _invalid_coupon_message(code)

    code_upper = coupon.code
    min_cart = float(coupon.min_cart)
    lines = [
        f"Coupon '{code_upper}' is active: {coupon.description}",
        f"  Discount   : {coupon.discount_pct}% off",
        f"  Minimum cart: ${min_cart:.2f}",
    ]

    if cart_total is None:
        lines.append(
            "  Status     : Valid. Provide a cart total to confirm applicability and savings."
        )
        return "\n".join(lines)

    if cart_total < min_cart:
        lines.append(
            f"  Status     : Not applicable — cart total ${cart_total:.2f} is below the "
            f"${min_cart:.2f} minimum."
        )
        return "\n".join(lines)

    discount_amount = cart_total * (coupon.discount_pct / 100)
    final_total = cart_total - discount_amount
    lines.extend(
        [
            f"  Status     : Applicable for cart total ${cart_total:.2f}",
            f"  You would save: ${discount_amount:.2f}",
            f"  Estimated total after discount: ${final_total:.2f}",
        ]
    )
    return "\n".join(lines)


@tool
def apply_coupon(code: str, cart_total: float) -> str:
    """Apply a promotional coupon code to a shopping cart and return the discounted total.

    Validates the provided coupon code against ShopSphere's promotions database.
    If valid, computes and returns the discounted amount. If invalid or expired,
    returns an appropriate error message.

    Args:
        code: The alphanumeric promotional coupon code. Case-insensitive.
              Example: 'SUMMER20', 'WELCOME10', 'FLASH50'.
        cart_total: The current cart subtotal in USD before the discount is applied.
                    Must be a positive float value. Example: 200.0.

    Returns:
        A formatted string showing the discount applied, the amount saved, and
        the final cart total after the discount. Returns an error message if the
        coupon code is invalid, expired, or the cart total does not meet minimum
        requirements.
    """
    coupon = _lookup_active_coupon(code)
    if not coupon:
        return _invalid_coupon_message(code)

    code_upper = coupon.code
    min_cart = float(coupon.min_cart)
    if cart_total < min_cart:
        return (
            f"Coupon '{code_upper}' requires a minimum cart total of ${min_cart:.2f}. "
            f"Your current cart total is ${cart_total:.2f}."
        )

    discount_amount = cart_total * (coupon.discount_pct / 100)
    final_total = cart_total - discount_amount

    return (
        f"Coupon Applied: {code_upper} — {coupon.description}\n"
        f"  Original Total : ${cart_total:.2f}\n"
        f"  Discount       : -{coupon.discount_pct}% (−${discount_amount:.2f})\n"
        f"  Final Total    : ${final_total:.2f}"
    )
