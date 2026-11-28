-- Schema for DBMS Query Optimizer & Visualizer Benchmark Workload
-- Based on JOB-Complex research specifications: multi-table joins, non-key joins, text joins, skewed distributions

DROP TABLE IF EXISTS reviews CASCADE;
DROP TABLE IF EXISTS shipments CASCADE;
DROP TABLE IF EXISTS order_items CASCADE;
DROP TABLE IF EXISTS orders CASCADE;
DROP TABLE IF EXISTS products CASCADE;
DROP TABLE IF EXISTS categories CASCADE;
DROP TABLE IF EXISTS suppliers CASCADE;
DROP TABLE IF EXISTS customers CASCADE;

-- 1. Customers Table (skewed segments and cities)
CREATE TABLE customers (
    id SERIAL PRIMARY KEY,
    username VARCHAR(100) NOT NULL UNIQUE,
    email VARCHAR(150) NOT NULL,
    city VARCHAR(100) NOT NULL,
    state VARCHAR(50) NOT NULL,
    country VARCHAR(50) NOT NULL DEFAULT 'USA',
    segment VARCHAR(50) NOT NULL, -- 'Enterprise', 'SMB', 'Consumer', 'VIP'
    credit_tier VARCHAR(20) NOT NULL, -- 'Tier1', 'Tier2', 'Tier3'
    account_balance NUMERIC(12, 2) DEFAULT 0.00,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    status VARCHAR(30) DEFAULT 'ACTIVE'
);

-- 2. Categories Table
CREATE TABLE categories (
    id SERIAL PRIMARY KEY,
    category_code VARCHAR(50) NOT NULL UNIQUE, -- For non-key text joins
    name VARCHAR(100) NOT NULL,
    department VARCHAR(100) NOT NULL,
    tax_exempt BOOLEAN DEFAULT FALSE,
    description TEXT
);

-- 3. Suppliers Table
CREATE TABLE suppliers (
    id SERIAL PRIMARY KEY,
    supplier_code VARCHAR(50) NOT NULL UNIQUE, -- For non-key text joins
    company_name VARCHAR(150) NOT NULL,
    country VARCHAR(50) NOT NULL,
    rating NUMERIC(3, 2) NOT NULL,
    reliability_score INT NOT NULL,
    contact_email VARCHAR(150)
);

-- 4. Products Table
CREATE TABLE products (
    id SERIAL PRIMARY KEY,
    sku VARCHAR(60) NOT NULL UNIQUE,
    title VARCHAR(200) NOT NULL,
    category_code VARCHAR(50) NOT NULL, -- Non-key reference to categories(category_code)
    supplier_code VARCHAR(50) NOT NULL, -- Non-key reference to suppliers(supplier_code)
    price NUMERIC(10, 2) NOT NULL,
    cost NUMERIC(10, 2) NOT NULL,
    stock_quantity INT NOT NULL,
    weight_kg NUMERIC(6, 2) DEFAULT 1.0,
    status VARCHAR(30) DEFAULT 'AVAILABLE',
    description TEXT
);

-- 5. Orders Table
CREATE TABLE orders (
    id SERIAL PRIMARY KEY,
    customer_id INT NOT NULL REFERENCES customers(id),
    order_date TIMESTAMP WITH TIME ZONE NOT NULL,
    status VARCHAR(40) NOT NULL, -- 'COMPLETED', 'PENDING', 'CANCELLED', 'SHIPPED', 'RETURNED'
    total_amount NUMERIC(12, 2) NOT NULL,
    shipping_priority VARCHAR(20) DEFAULT 'STANDARD', -- 'STANDARD', 'EXPRESS', 'OVERNIGHT'
    sales_rep_code VARCHAR(40),
    discount_code VARCHAR(40)
);

-- 6. Order Items Table
CREATE TABLE order_items (
    id SERIAL PRIMARY KEY,
    order_id INT NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    product_id INT NOT NULL REFERENCES products(id),
    quantity INT NOT NULL,
    unit_price NUMERIC(10, 2) NOT NULL,
    discount_rate NUMERIC(4, 3) DEFAULT 0.000,
    line_status VARCHAR(30) DEFAULT 'FULFILLED'
);

-- 7. Shipments Table
CREATE TABLE shipments (
    id SERIAL PRIMARY KEY,
    order_id INT NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    carrier VARCHAR(60) NOT NULL, -- 'FedEx', 'UPS', 'DHL', 'USPS'
    tracking_number VARCHAR(100) NOT NULL,
    shipping_cost NUMERIC(8, 2) NOT NULL,
    estimated_days INT NOT NULL,
    actual_days INT NOT NULL,
    delivered_at TIMESTAMP WITH TIME ZONE
);

-- 8. Reviews Table (Skewed review text and ratings)
CREATE TABLE reviews (
    id SERIAL PRIMARY KEY,
    product_id INT NOT NULL REFERENCES products(id),
    customer_id INT NOT NULL REFERENCES customers(id),
    rating INT NOT NULL CHECK (rating BETWEEN 1 AND 5),
    review_text TEXT NOT NULL,
    sentiment_tag VARCHAR(40) NOT NULL, -- 'urgent', 'critical', 'positive', 'neutral', 'negative'
    helpful_votes INT DEFAULT 0,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Indexes (strategically created so optimizer has choices between Seq Scan, Index Scan, Bitmap Scan)
CREATE INDEX idx_customers_city ON customers(city);
CREATE INDEX idx_customers_segment ON customers(segment);
CREATE INDEX idx_orders_customer_id ON orders(customer_id);
CREATE INDEX idx_orders_order_date ON orders(order_date);
CREATE INDEX idx_orders_status ON orders(status);
CREATE INDEX idx_order_items_order_id ON order_items(order_id);
CREATE INDEX idx_order_items_product_id ON order_items(product_id);
CREATE INDEX idx_products_category ON products(category_code);
CREATE INDEX idx_products_price ON products(price);
CREATE INDEX idx_reviews_product_id ON reviews(product_id);
CREATE INDEX idx_shipments_order_id ON shipments(order_id);
