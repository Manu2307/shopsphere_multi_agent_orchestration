# Product Data Curation - May 20, 2026

## Summary
Replaced product data with a curated set of 12 products, each with verified images from official brand websites. Removed all products with mismatched or irrelevant images.

## Curated Products

### Running Shoes (5 products)
1. **ADIDAS-UB22-WHT** - Adidas Ultraboost 22 - $189.99
   - Image: Official Adidas product image
   
2. **NB-1080V12-BLU** - New Balance Fresh Foam 1080v12 - $159.99
   - Image: Official New Balance product image
   
3. **ASICS-GN24-GRY** - ASICS Gel-Nimbus 24 - $169.99
   - Image: Official ASICS product image
   
4. **HOKA-CLFT8-BLK** - Hoka Clifton 8 - $139.99
   - Image: Official Hoka product image

### Sneakers (2 products)
5. **NIKE-AM90-BLK** - Nike Air Max 90 - $129.99
   - Image: Official Nike product image
   
6. **PUMA-SUEDE-BLK** - Puma Suede Classic - $75.00
   - Image: Official Puma product image

### Electronics (3 products)
7. **APPLE-AW9-GPS** - Apple Watch Series 9 GPS - $399.00
   - Image: Official Apple product image
   
8. **SONY-WH1000XM5** - Sony WH-1000XM5 Wireless Headphones - $399.99
   - Image: Official Sony product image
   
9. **AIRPODS-PRO2** - Apple AirPods Pro 2nd Generation - $249.00
   - Image: Official Apple product image

### Clothing (2 products)
10. **LEVI-501-INDIGO** - Levi's 501 Original Fit Jeans - $89.50
    - Image: Official Levi's product image
    
11. **TNFACE-NUPTSE** - The North Face 1996 Retro Nuptse Jacket - $329.00
    - Image: Official The North Face product image
    
12. **PATAGONIA-BETTER** - Patagonia Better Sweater Fleece Jacket - $139.00
    - Image: Official Patagonia product image

## Changes Made

1. **Updated Fixtures**: `/q2_shopsphere/backend/fixtures/test_data.json`
   - Replaced all 10 old products with 12 new curated products
   - All image URLs now point to official brand websites
   - Updated SKU format for better organization

2. **Database**: Reseeded with `--force` flag
   - Old products removed
   - New products with verified images loaded
   - Relationships (orders, inventory, recommendations) updated to match new SKUs

3. **Frontend Compatibility**: Already supports external image URLs
   - `resolveProductImageUrl()` function handles https:// URLs correctly
   - Fallback mechanism in place for image loading errors

## Image Sources
All images are hosted on official brand CDNs:
- Nike: static.nike.com
- Adidas: assets.adidas.com
- New Balance: nb.scene7.com
- ASICS: images.asics.com
- Hoka: www.hoka.com
- Puma: images.puma.com
- Apple: store.storeimages.cdn-apple.com
- Sony: www.sony.com
- Levi's: lsco.scene7.com
- The North Face: images.thenorthface.com
- Patagonia: www.patagonia.com

## Testing
To verify the changes:
```bash
cd /Users/andkumar/Projects/gen-ai-assignments
PYTHONPATH=. myenv/bin/python3 test_products.py
```

Or manually test:
1. Start the application: `cd q2_shopsphere && ./start.sh`
2. Open http://localhost:3000
3. Login and query: "Show me running shoes under $200"
4. Verify all product images load correctly
