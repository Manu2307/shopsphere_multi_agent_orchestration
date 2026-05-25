#!/bin/bash
# Verify product images and chat API product payloads
set -e
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
API="http://localhost:8000"
FE="http://localhost:3000"

echo "=== 1. Static product images (frontend) ==="
for sku in SKU-001 SKU-002 SKU-004 SKU-006 SKU-010; do
  code=$(curl -s -o /dev/null -w "%{http_code}" "$FE/images/products/${sku}.jpg")
  echo "  $sku.jpg -> HTTP $code"
  [ "$code" = "200" ] || exit 1
done

echo "=== 2. DB image URLs via /api/products ==="
curl -sf "$API/api/products" | python3 -c "
import json, sys
products = json.load(sys.stdin)
for p in products:
    assert p['image_url'].startswith('/images/products/'), p
print(f'  {len(products)} products, all local image paths OK')
"

echo "=== 3. Product tool: running shoes under \$150 ==="
cd "$ROOT"
PYTHONPATH="$ROOT" myenv/bin/python -c "
from q2_shopsphere.backend.tools.product_tools import search_products
from q2_shopsphere.backend.database import SessionLocal
from q2_shopsphere.backend.product_catalog import products_from_tool_observations

out = search_products.invoke({'query': 'running shoes', 'max_price': 150})
assert 'SKU-004' in out and 'SKU-006' in out
tools = [{'tool': 'search_products', 'observation': out}]
db = SessionLocal()
prods = products_from_tool_observations(db, tools)
db.close()
assert len(prods) == 2, prods
for p in prods:
    assert p['image_url'].startswith('/images/products/')
    print(f\"  {p['sku']}: {p['image_url']} - {p['name']} \${p['price']}\")
"

echo "=== All checks passed ==="
