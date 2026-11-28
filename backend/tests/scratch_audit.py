import sys
import os
import json

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.database.connection import get_db_connection
from app.services.query_executor import QueryExecutor

test_queries = [
    # 1. Multiple group columns causing aggregate misestimate feeding Sort
    ("Q_Multi_Group_Sort", """
        SELECT c.country, c.city, c.segment, COUNT(*) 
        FROM customers c 
        GROUP BY c.country, c.city, c.segment 
        ORDER BY count DESC;
    """),
    # 2. Correlated joins
    ("Q_Correlated_Join", """
        SELECT o.status, c.segment, COUNT(*)
        FROM orders o
        JOIN customers c ON o.customer_id = c.id
        WHERE c.country = 'USA' AND o.total_amount > 500
        GROUP BY o.status, c.segment
        ORDER BY count DESC;
    """),
    # 3. High Q error but 0.05ms execution
    ("Q_Fast_High_Q", """
        SELECT * FROM categories WHERE name = 'Electronics';
    """)
]

for name, sql in test_queries:
    print(f"\n{'='*30} {name} {'='*30}")
    res = QueryExecutor.execute_and_analyze(sql=sql, analyze=True, buffers=True)
    print(f"Max Q-Error: {res.q_error_summary.max_q_error}x (Valid nodes: {res.q_error_summary.valid_nodes_count})")
    print("Plan Tree Nodes:")
    def print_node(n, depth=0):
        print(f"{'  '*depth}- {n.node_type} ({n.relation_name or ''}): Est={n.plan_rows}, Act={n.actual_rows}, Time={n.actual_total_time}ms, Self={n.exclusive_time}ms ({n.exclusive_pct}%), Q={n.q_error}x ({n.q_error_status})")
        for c in n.children:
            print_node(c, depth+1)
    print_node(res.plan_tree)
    print(f"Diagnostics ({len(res.diagnostics)} alerts):")
    for d in res.diagnostics:
        print(f"  [{d.severity}] {d.category} - {d.title}")
        print(f"    Evidence: {d.evidence}")
        print(f"    Desc: {d.description}")
        print(f"    Impact: {d.performance_impact}")
