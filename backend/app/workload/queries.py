from typing import List
from ..models.schemas import WorkloadQuery

BENCHMARK_WORKLOAD: List[WorkloadQuery] = [
    WorkloadQuery(
        id="Q1",
        name="Correlated Customer Segment & Order Spend",
        category="Correlated Filters & Joins",
        description="Joins customers and orders with correlated filters (VIP/Enterprise segment with high spend). Triggers independence assumption violations.",
        sql="""
SELECT 
    c.segment,
    c.city,
    COUNT(o.id) AS total_orders,
    AVG(o.total_amount) AS avg_order_value,
    SUM(o.total_amount) AS aggregate_revenue
FROM customers c
JOIN orders o ON c.id = o.customer_id
WHERE c.country = 'USA'
  AND c.segment IN ('VIP', 'Enterprise')
  AND c.credit_tier = 'Tier1'
  AND o.status = 'COMPLETED'
  AND o.total_amount > 200.00
GROUP BY c.segment, c.city
HAVING COUNT(o.id) > 2
ORDER BY aggregate_revenue DESC;
""",
        tags=["correlated-filters", "aggregation", "multi-predicate"]
    ),
    WorkloadQuery(
        id="Q2",
        name="4-Table Delivery Performance & Carrier Analytics",
        category="Multi-Table Join",
        description="Multi-table join (customers, orders, shipments, order_items) evaluating carrier performance across priority levels.",
        sql="""
SELECT 
    s.carrier,
    o.shipping_priority,
    COUNT(DISTINCT o.id) AS shipment_count,
    AVG(s.actual_days) AS avg_delivery_days,
    AVG(s.shipping_cost) AS avg_shipping_cost,
    SUM(oi.quantity * oi.unit_price) AS shipped_goods_value
FROM orders o
JOIN customers c ON o.customer_id = c.id
JOIN shipments s ON o.id = s.order_id
JOIN order_items oi ON o.id = oi.order_id
WHERE o.status = 'COMPLETED'
  AND c.status = 'ACTIVE'
  AND s.actual_days > 2
GROUP BY s.carrier, o.shipping_priority
ORDER BY avg_delivery_days DESC, shipment_count DESC;
""",
        tags=["4-table-join", "group-by", "order-by"]
    ),
    WorkloadQuery(
        id="Q3",
        name="Non-Key Text Join on Supplier & Product Catalog",
        category="Non-Key Join",
        description="Joins products to suppliers on non-key text column (products.supplier_code = suppliers.supplier_code) with text pattern filters.",
        sql="""
SELECT 
    s.supplier_code,
    s.company_name,
    s.country,
    s.rating AS supplier_rating,
    COUNT(p.id) AS active_products_supplied,
    AVG(p.price) AS avg_catalog_price,
    SUM(p.stock_quantity) AS total_warehouse_units
FROM suppliers s
JOIN products p ON s.supplier_code = p.supplier_code
WHERE s.company_name ILIKE '%Logistics%'
  AND s.reliability_score >= 70
  AND p.status = 'AVAILABLE'
  AND p.price BETWEEN 20.00 AND 1200.00
GROUP BY s.supplier_code, s.company_name, s.country, s.rating
ORDER BY active_products_supplied DESC;
""",
        tags=["non-key-join", "text-ilike", "supplier-analytics"]
    ),
    WorkloadQuery(
        id="Q4",
        name="Defective Sentiment & Customer Review Analysis",
        category="Complex Text LIKE & Skew",
        description="Scans reviews using text pattern matching ('%defective%') joined with products and categories.",
        sql="""
SELECT 
    cat.name AS category_name,
    p.title AS product_name,
    r.rating,
    r.sentiment_tag,
    r.review_text,
    r.helpful_votes
FROM reviews r
JOIN products p ON r.product_id = p.id
JOIN categories cat ON p.category_code = cat.category_code
WHERE (r.review_text LIKE '%defective%' OR r.review_text LIKE '%frustrated%' OR r.review_text LIKE '%delay%')
  AND r.rating <= 3
  AND r.sentiment_tag IN ('critical', 'urgent', 'negative')
ORDER BY r.helpful_votes DESC, r.rating ASC
LIMIT 50;
""",
        tags=["text-like", "non-key-text-join", "sentiment", "limit"]
    ),
    WorkloadQuery(
        id="Q5",
        name="Column-to-Column Comparison on Shipping Delay",
        category="Column-to-Column Comparison",
        description="Evaluates late deliveries where actual shipping days exceeded estimated days (shipments.actual_days > shipments.estimated_days).",
        sql="""
SELECT 
    c.id AS customer_id,
    c.username,
    c.segment,
    o.id AS order_id,
    s.carrier,
    s.estimated_days,
    s.actual_days,
    (s.actual_days - s.estimated_days) AS days_delayed,
    o.total_amount
FROM shipments s
JOIN orders o ON s.order_id = o.id
JOIN customers c ON o.customer_id = c.id
WHERE s.actual_days > s.estimated_days
  AND o.status = 'COMPLETED'
  AND c.segment IN ('VIP', 'Enterprise')
ORDER BY days_delayed DESC, o.total_amount DESC;
""",
        tags=["column-comparison", "shipping-delay", "3-table-join"]
    ),
    WorkloadQuery(
        id="Q6",
        name="5-Table Full Enterprise Sales Pipeline",
        category="5-Table Join",
        description="5-table join across customers, orders, order_items, products, and categories with multiple range predicates.",
        sql="""
SELECT 
    cat.department,
    cat.name AS category_name,
    COUNT(DISTINCT o.id) AS distinct_orders,
    SUM(oi.quantity) AS total_units_sold,
    SUM(oi.quantity * oi.unit_price * (1.0 - oi.discount_rate)) AS net_sales_revenue
FROM categories cat
JOIN products p ON cat.category_code = p.category_code
JOIN order_items oi ON p.id = oi.product_id
JOIN orders o ON oi.order_id = o.id
JOIN customers c ON o.customer_id = c.id
WHERE c.country = 'USA'
  AND o.status = 'COMPLETED'
  AND p.price >= 50.00
  AND oi.line_status = 'FULFILLED'
GROUP BY cat.department, cat.name
HAVING SUM(oi.quantity) > 10
ORDER BY net_sales_revenue DESC;
""",
        tags=["5-table-join", "revenue-analytics", "department-sales"]
    ),
    WorkloadQuery(
        id="Q7",
        name="Order Item Margin Calculation & Sorting",
        category="Sorting & Calculations",
        description="Calculates gross profit margins per order item requiring calculation-based sorting and joins.",
        sql="""
SELECT 
    oi.id AS line_item_id,
    p.sku,
    p.title,
    oi.quantity,
    oi.unit_price,
    p.cost,
    ((oi.unit_price - p.cost) * oi.quantity) AS estimated_gross_profit,
    o.order_date
FROM order_items oi
JOIN products p ON oi.product_id = p.id
JOIN orders o ON oi.order_id = o.id
WHERE oi.quantity >= 3
  AND oi.unit_price > p.cost
  AND o.status = 'COMPLETED'
ORDER BY estimated_gross_profit DESC
LIMIT 100;
""",
        tags=["calculated-fields", "explicit-sort", "limit"]
    ),
    WorkloadQuery(
        id="Q8",
        name="High-Value Basket Scan on Inactive/Suspended Accounts",
        category="Selective Filter Scan",
        description="Selective filter on customers with account anomalies and large order totals, testing Index Scan vs Seq Scan choice.",
        sql="""
SELECT 
    c.id AS customer_id,
    c.username,
    c.account_balance,
    c.status AS customer_status,
    COUNT(o.id) AS pending_orders_count,
    SUM(o.total_amount) AS total_pending_value
FROM customers c
JOIN orders o ON c.id = o.customer_id
WHERE c.status = 'SUSPENDED'
  AND o.total_amount > 500.00
GROUP BY c.id, c.username, c.account_balance, c.status
ORDER BY total_pending_value DESC;
""",
        tags=["selective-filter", "account-anomaly", "group-by"]
    ),
    WorkloadQuery(
        id="Q9",
        name="Zipfian Skewed Customer Review Engagement",
        category="Zipfian Skew",
        description="Examines top review-generating customers and their associated orders, testing optimizer hash join behavior under high skew.",
        sql="""
SELECT 
    c.username,
    c.segment,
    COUNT(DISTINCT r.id) AS reviews_written,
    AVG(r.rating) AS avg_given_rating,
    COUNT(DISTINCT o.id) AS lifetime_orders,
    SUM(o.total_amount) AS lifetime_spend
FROM customers c
JOIN reviews r ON c.id = r.customer_id
LEFT JOIN orders o ON c.id = o.customer_id
WHERE c.country = 'USA'
GROUP BY c.id, c.username, c.segment
HAVING COUNT(DISTINCT r.id) >= 2
ORDER BY reviews_written DESC, lifetime_spend DESC
LIMIT 50;
""",
        tags=["skewed-distribution", "left-join", "multi-aggregation"]
    ),
    WorkloadQuery(
        id="Q10",
        name="6-Table End-to-End Enterprise Fulfillment Pipeline",
        category="6-Table Complex Join",
        description="End-to-end join across customers, orders, order_items, products, suppliers, and shipments with complex multi-table constraints.",
        sql="""
SELECT 
    c.segment,
    s_sup.country AS supplier_origin,
    sh.carrier,
    COUNT(DISTINCT o.id) AS delivered_orders,
    AVG(sh.actual_days) AS avg_fulfillment_latency,
    SUM(oi.quantity * oi.unit_price) AS total_pipeline_value
FROM customers c
JOIN orders o ON c.id = o.customer_id
JOIN shipments sh ON o.id = sh.order_id
JOIN order_items oi ON o.id = oi.order_id
JOIN products p ON oi.product_id = p.id
JOIN suppliers s_sup ON p.supplier_code = s_sup.supplier_code
WHERE o.status = 'COMPLETED'
  AND c.credit_tier IN ('Tier1', 'Tier2')
  AND p.status = 'AVAILABLE'
  AND s_sup.reliability_score >= 75
GROUP BY c.segment, s_sup.country, sh.carrier
ORDER BY total_pipeline_value DESC;
""",
        tags=["6-table-join", "complex-workload", "multi-constraint"]
    )
]

def get_workload_queries() -> List[WorkloadQuery]:
    return BENCHMARK_WORKLOAD

def get_query_by_id(qid: str) -> WorkloadQuery:
    for q in BENCHMARK_WORKLOAD:
        if q.id.upper() == qid.upper():
            return q
    raise ValueError(f"Workload query with ID '{qid}' not found.")
