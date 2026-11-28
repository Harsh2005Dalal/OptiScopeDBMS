"""
Seed database script to generate realistic, skewed, correlated benchmark data
designed to test PostgreSQL query optimizer behaviors, cardinality errors,
and alternative execution plans (as outlined in Leis et al. 2025 and JOB-Complex).
"""

import os
import random
import sys
import psycopg
from datetime import datetime, timedelta, timezone

def generate_and_seed_data(conn_str: str, scale: int = 1):
    print("Connecting to PostgreSQL to initialize schema and seed benchmark data...")
    with psycopg.connect(conn_str) as conn:
        with conn.cursor() as cur:
            # 1. Execute schema creation
            schema_path = os.path.join(os.path.dirname(__file__), "..", "..", "sql", "01_schema.sql")
            with open(schema_path, "r", encoding="utf-8") as f:
                schema_sql = f.read()
            print("Creating tables and indexes...")
            cur.execute(schema_sql)
            conn.commit()

            # Random generator with fixed seed for exact reproducibility across runs
            rng = random.Random(42)

            # 2. Seed Categories (20 categories across 5 departments)
            print("Seeding categories...")
            departments = ["Electronics", "Office Supplies", "Industrial", "Home & Garden", "Apparel"]
            categories = [
                ("CAT_ELEC_COMP", "Computer Hardware", "Electronics", False, "Laptops, Desktops, Components"),
                ("CAT_ELEC_MOB", "Mobile Phones", "Electronics", False, "Smartphones and Accessories"),
                ("CAT_ELEC_AUD", "Audio & Sound", "Electronics", False, "Headphones, Speakers, Amplifiers"),
                ("CAT_ELEC_CAM", "Cameras & Optics", "Electronics", False, "Digital SLR, Lenses, Drones"),
                ("CAT_OFF_FURN", "Office Furniture", "Office Supplies", False, "Desks, Ergonomic Chairs"),
                ("CAT_OFF_STAT", "Stationery", "Office Supplies", True, "Paper, Pens, Organizers"),
                ("CAT_OFF_PRN", "Printers & Ink", "Office Supplies", False, "Laser Printers, Cartridges"),
                ("CAT_IND_TOOL", "Power Tools", "Industrial", False, "Drills, Saws, Toolkits"),
                ("CAT_IND_SAFE", "Safety Equipment", "Industrial", True, "Helmets, Gloves, Masks"),
                ("CAT_IND_ELEC", "Electrical Components", "Industrial", False, "Relays, Sensors, Wires"),
                ("CAT_HOM_KITCH", "Kitchen Appliances", "Home & Garden", False, "Blenders, Ovens, Cookware"),
                ("CAT_HOM_GARD", "Gardening Tools", "Home & Garden", True, "Lawnmowers, Hoses, Seeds"),
                ("CAT_HOM_DEC", "Home Decor", "Home & Garden", False, "Rugs, Lamps, Wall Art"),
                ("CAT_APP_MENS", "Men's Apparel", "Apparel", False, "Jackets, Shirts, Pants"),
                ("CAT_APP_WOMN", "Women's Apparel", "Apparel", False, "Dresses, Tops, Shoes"),
                ("CAT_APP_ATHL", "Athletic Gear", "Apparel", False, "Sportswear, Running Shoes"),
                ("CAT_APP_ACC", "Accessories", "Apparel", False, "Watches, Bags, Belts"),
                ("CAT_ELEC_NET", "Networking Gear", "Electronics", False, "Routers, Switches, Cables"),
                ("CAT_IND_MEAS", "Measurement Devices", "Industrial", False, "Multimeters, Calipers"),
                ("CAT_OFF_STOR", "Storage & Archiving", "Office Supplies", True, "Cabinets, Bins, Shelves")
            ]
            cur.executemany(
                "INSERT INTO categories (category_code, name, department, tax_exempt, description) VALUES (%s, %s, %s, %s, %s)",
                categories
            )

            # 3. Seed Suppliers (50 suppliers)
            print("Seeding suppliers...")
            countries = ["USA", "Germany", "Japan", "South Korea", "Taiwan", "UK", "Canada", "China"]
            suppliers = []
            for i in range(1, 51):
                sup_code = f"SUP_{i:03d}"
                c_name = f"Supplier {i} Global Logistics Ltd" if i % 4 == 0 else f"Apex Industrial Parts {i} Corp"
                country = rng.choice(countries)
                rating = round(rng.uniform(3.0, 5.0), 2)
                rel_score = rng.randint(60, 100)
                email = f"contact@supplier{i}.com"
                suppliers.append((sup_code, c_name, country, rating, rel_score, email))
            cur.executemany(
                "INSERT INTO suppliers (supplier_code, company_name, country, rating, reliability_score, contact_email) VALUES (%s, %s, %s, %s, %s, %s)",
                suppliers
            )

            # 4. Seed Customers (2,000 customers with strong correlation between segment & credit tier)
            print("Seeding customers...")
            cities_data = [
                ("New York", "NY", "USA"), ("San Francisco", "CA", "USA"), ("Austin", "TX", "USA"),
                ("Seattle", "WA", "USA"), ("Chicago", "IL", "USA"), ("Boston", "MA", "USA"),
                ("Munich", "BY", "Germany"), ("Berlin", "BE", "Germany"), ("Tokyo", "TYO", "Japan"),
                ("Toronto", "ON", "Canada"), ("London", "ENG", "UK")
            ]
            num_customers = 2000 * scale
            customers = []
            now = datetime.now(timezone.utc)
            for i in range(1, num_customers + 1):
                uname = f"user_{i:05d}"
                email = f"user_{i}@example.com"
                city, state, country = rng.choice(cities_data)

                # Skewed segment distribution: 10% VIP, 20% Enterprise, 30% SMB, 40% Consumer
                seg_r = rng.random()
                if seg_r < 0.10:
                    segment = "VIP"
                    credit_tier = "Tier1" if rng.random() < 0.90 else "Tier2" # Strong correlation!
                elif seg_r < 0.30:
                    segment = "Enterprise"
                    credit_tier = "Tier1" if rng.random() < 0.75 else "Tier2"
                elif seg_r < 0.60:
                    segment = "SMB"
                    credit_tier = "Tier2" if rng.random() < 0.70 else "Tier3"
                else:
                    segment = "Consumer"
                    credit_tier = "Tier3" if rng.random() < 0.80 else "Tier2"

                bal = round(rng.uniform(0.0, 15000.0), 2) if credit_tier == "Tier1" else round(rng.uniform(0.0, 1000.0), 2)
                c_date = now - timedelta(days=rng.randint(30, 1200))
                status = "ACTIVE" if rng.random() < 0.92 else "SUSPENDED"
                customers.append((uname, email, city, state, country, segment, credit_tier, bal, c_date, status))

            cur.executemany(
                "INSERT INTO customers (username, email, city, state, country, segment, credit_tier, account_balance, created_at, status) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                customers
            )

            # 5. Seed Products (1,000 products)
            print("Seeding products...")
            num_products = 1000 * scale
            products = []
            category_codes = [c[0] for c in categories]
            supplier_codes = [s[0] for s in suppliers]

            for i in range(1, num_products + 1):
                sku = f"SKU-{i:05d}"
                cat = rng.choice(category_codes)
                sup = rng.choice(supplier_codes)
                # Skewed price distribution
                if "ELEC" in cat:
                    cost = round(rng.uniform(100.0, 2000.0), 2)
                    price = round(cost * rng.uniform(1.15, 1.60), 2)
                elif "IND" in cat:
                    cost = round(rng.uniform(50.0, 800.0), 2)
                    price = round(cost * rng.uniform(1.20, 1.80), 2)
                else:
                    cost = round(rng.uniform(5.0, 150.0), 2)
                    price = round(cost * rng.uniform(1.25, 2.20), 2)

                stock = rng.randint(0, 500) if rng.random() > 0.05 else 0
                weight = round(rng.uniform(0.1, 25.0), 2)
                status = "AVAILABLE" if stock > 0 else "OUT_OF_STOCK"
                title = f"Pro Grade {cat[4:].replace('_', ' ')} Model {i}"
                desc = f"Engineered precision {title} with heavy duty parts from {sup}."
                products.append((sku, title, cat, sup, price, cost, stock, weight, status, desc))

            cur.executemany(
                "INSERT INTO products (sku, title, category_code, supplier_code, price, cost, stock_quantity, weight_kg, status, description) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                products
            )

            # 6. Seed Orders (10,000 orders)
            # Power law / Zipfian customer skew: 10% of customers place 60% of all orders
            print("Seeding orders...")
            num_orders = 10000 * scale
            orders = []
            vip_customer_ids = list(range(1, max(2, int(num_customers * 0.10))))
            regular_customer_ids = list(range(max(2, int(num_customers * 0.10)), num_customers + 1))
            order_statuses = ["COMPLETED", "PENDING", "CANCELLED", "SHIPPED", "RETURNED"]
            shipping_priorities = ["STANDARD", "EXPRESS", "OVERNIGHT"]

            for i in range(1, num_orders + 1):
                # 60% of orders come from top 10% customers
                if rng.random() < 0.60:
                    c_id = rng.choice(vip_customer_ids)
                else:
                    c_id = rng.choice(regular_customer_ids)

                o_date = now - timedelta(days=rng.randint(1, 730), hours=rng.randint(0, 23))
                status = rng.choices(order_statuses, weights=[0.65, 0.10, 0.05, 0.15, 0.05])[0]
                tot_amt = round(rng.uniform(25.0, 3500.0), 2)
                priority = rng.choice(shipping_priorities)
                rep = f"REP_{rng.randint(1, 20):02d}"
                disc = f"DISC_{rng.randint(10, 30)}" if rng.random() < 0.35 else None
                orders.append((c_id, o_date, status, tot_amt, priority, rep, disc))

            cur.executemany(
                "INSERT INTO orders (customer_id, order_date, status, total_amount, shipping_priority, sales_rep_code, discount_code) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                orders
            )

            # 7. Seed Order Items (30,000 items)
            print("Seeding order items...")
            order_items = []
            for o_id in range(1, num_orders + 1):
                num_items = rng.choices([1, 2, 3, 4, 5, 8], weights=[0.40, 0.30, 0.15, 0.08, 0.05, 0.02])[0]
                for _ in range(num_items):
                    p_id = rng.randint(1, num_products)
                    qty = rng.randint(1, 5)
                    unit_price = round(rng.uniform(10.0, 500.0), 2)
                    disc_rate = round(rng.choice([0.0, 0.05, 0.10, 0.15, 0.25]), 3)
                    line_st = "FULFILLED" if rng.random() < 0.90 else "BACKORDER"
                    order_items.append((o_id, p_id, qty, unit_price, disc_rate, line_st))

            cur.executemany(
                "INSERT INTO order_items (order_id, product_id, quantity, unit_price, discount_rate, line_status) VALUES (%s, %s, %s, %s, %s, %s)",
                order_items
            )

            # 8. Seed Shipments (8,000 shipments for completed/shipped orders)
            print("Seeding shipments...")
            shipments = []
            carriers = ["FedEx", "UPS", "DHL", "USPS"]
            for o_id in range(1, int(num_orders * 0.85)):
                carrier = rng.choice(carriers)
                track_no = f"TRK-{carrier[:3].upper()}-{rng.randint(10000000, 99999999)}"
                cost = round(rng.uniform(6.5, 85.0), 2)
                est_days = rng.randint(2, 7)
                # Delay skew: 25% delayed shipments (actual > estimated)
                if rng.random() < 0.25:
                    act_days = est_days + rng.randint(1, 5)
                else:
                    act_days = max(1, est_days - rng.randint(0, 1))
                deliv = now - timedelta(days=rng.randint(1, 400))
                shipments.append((o_id, carrier, track_no, cost, est_days, act_days, deliv))

            cur.executemany(
                "INSERT INTO shipments (order_id, carrier, tracking_number, shipping_cost, estimated_days, actual_days, delivered_at) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                shipments
            )

            # 9. Seed Reviews (8,000 reviews with text patterns and sentiment)
            print("Seeding reviews...")
            reviews = []
            sentiment_tags = ["positive", "neutral", "negative", "critical", "urgent"]
            sample_texts = [
                ("Great product, exceeded all expectations and works flawlessly!", "positive", 5),
                ("Solid performance for the price, definitely worth considering.", "positive", 4),
                ("Average experience, build quality is acceptable but shipping was late.", "neutral", 3),
                ("Noticeable delay in delivery, packaging was bent.", "neutral", 3),
                ("Product had defective component right out of the box. Highly frustrated.", "critical", 1),
                ("Quality dropped after two weeks of usage. Urgent replacement requested.", "urgent", 1),
                ("Terrible customer support and defective hardware. Do not buy.", "negative", 1),
                ("Fast shipping, immaculate condition and exactly as described.", "positive", 5)
            ]

            for i in range(1, 8000 * scale + 1):
                p_id = rng.randint(1, num_products)
                c_id = rng.randint(1, num_customers)
                txt, tag, base_rating = rng.choice(sample_texts)
                rating = max(1, min(5, base_rating + rng.randint(-1, 0)))
                votes = rng.randint(0, 120) if rng.random() < 0.3 else 0
                r_date = now - timedelta(days=rng.randint(1, 500))
                reviews.append((p_id, c_id, rating, txt, tag, votes, r_date))

            cur.executemany(
                "INSERT INTO reviews (product_id, customer_id, rating, review_text, sentiment_tag, helpful_votes, created_at) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                reviews
            )

            # 10. Run ANALYZE to update PostgreSQL optimizer catalog statistics!
            print("Running ANALYZE on all tables to populate pg_statistic catalog...")
            cur.execute("ANALYZE;")
            conn.commit()

            print("Database setup and seeding completed successfully!")

if __name__ == "__main__":
    db_host = os.environ.get("POSTGRES_HOST", "localhost")
    db_port = os.environ.get("POSTGRES_PORT", "5432")
    db_name = os.environ.get("POSTGRES_DB", "query_optimizer_db")
    db_user = os.environ.get("POSTGRES_USER", "postgres")
    db_pass = os.environ.get("POSTGRES_PASSWORD", "admin")
    conn_uri = f"postgresql://{db_user}:{db_pass}@{db_host}:{db_port}/{db_name}"
    generate_and_seed_data(conn_uri)
