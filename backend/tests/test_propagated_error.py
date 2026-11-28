import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.models.schemas import ParsedPlanNode
from app.services.diagnostic_engine import DiagnosticEngine
from app.services.cardinality_analyzer import CardinalityAnalyzer

def build_test_tree_propagated_sort():
    """
    Child (Aggregate): est=1000, act=50 (Q=20x Overestimate).
    Parent (Sort): est=1000, act=50 (Q=20x Overestimate, inherited from Aggregate).
    """
    agg = ParsedPlanNode(
        node_id="node_agg",
        node_type="Aggregate",
        plan_rows=1000.0,
        actual_rows=50.0,
        actual_loops=1,
        inclusive_time=15.0,
        exclusive_time=12.0,
        exclusive_pct=75.0,
        children=[]
    )
    sort = ParsedPlanNode(
        node_id="node_sort",
        node_type="Sort",
        plan_rows=1000.0,
        actual_rows=50.0,
        actual_loops=1,
        inclusive_time=16.0,
        exclusive_time=1.0,
        exclusive_pct=6.25,
        children=[agg]
    )
    CardinalityAnalyzer.analyze_plan(sort)
    alerts = DiagnosticEngine.evaluate(sort)
    return sort, agg, alerts

sort, agg, alerts = build_test_tree_propagated_sort()
print(f"Sort Error Origin: {sort.error_origin}, Propagated From: {sort.propagated_from_node_type} ({sort.propagated_from_node_id})")
print(f"Agg Error Origin: {agg.error_origin}")
print(f"Alerts generated: {len(alerts)}")
for a in alerts:
    print(f"  [{a.severity}] {a.title}")
    print(f"    Originating Node: {a.originating_node_id}, is_performance_concern={a.is_performance_concern}")
    print(f"    Impact: {a.performance_impact}")
