#!/usr/bin/env python3
import requests
import json

# Test product listing
print("Testing product listing...")
try:
    response = requests.get("http://localhost:8000/api/products", timeout=5)
    if response.status_code == 200:
        products = response.json()
        print(f"✓ Got {len(products)} products")
        for p in products[:3]:
            print(f"  - {p['sku']}: {p['name']}")
            print(f"    Image: {p['image_url'][:60]}...")
    else:
        print(f"✗ Error: {response.status_code}")
except Exception as e:
    print(f"✗ Connection error: {e}")

# Test chat query for running shoes
print("\nTesting chat query for running shoes...")
try:
    response = requests.post(
        "http://localhost:8000/api/chat",
        json={"message": "Show me running shoes under $200"},
        headers={"Authorization": "Bearer test_token"},
        timeout=30
    )
    if response.status_code == 200:
        data = response.json()
        print(f"✓ Response received")
        print(f"  Message: {data['response'][:100]}...")
        if 'products' in data:
            print(f"  Products: {len(data['products'])} items")
            for p in data['products'][:2]:
                print(f"    - {p['sku']}: {p['name']} (${p['price']})")
    else:
        print(f"✗ Error: {response.status_code}")
except Exception as e:
    print(f"✗ Connection error: {e}")
