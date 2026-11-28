import pytest
from app.services.explain_parser import ExplainParser
from app.services.cardinality_analyzer import CardinalityAnalyzer
from app.services.diagnostic_engine import DiagnosticEngine

def test_accurate_plan_no_cardinality_warnings():
    """
    Verifies that accurate execution plans (e.g. Aggregate -> Append -> Seq Scan with ~1x Q-error)
    do NOT generate any cardinality warnings or false alerts.
    """
    plan_json = [
        {
            "Plan": {
                "Node Type": "Aggregate",
                "Strategy": "Plain",
                "Plan Rows": 1,
                "Actual Rows": 1,
                "Actual Loops": 1,
                "Actual Total Time": 1.25,
                "Plans": [
                    {
                        "Node Type": "Append",
                        "Plan Rows": 200,
                        "Actual Rows": 200,
                        "Actual Loops": 1,
                        "Actual Total Time": 1.10,
                        "Plans": [
                            {
                                "Node Type": "Seq Scan",
                                "Relation Name": "orders_2023",
                                "Plan Rows": 100,
                                "Actual Rows": 100,
                                "Actual Loops": 1,
                                "Actual Total Time": 0.50
                            },
                            {
                                "Node Type": "Seq Scan",
                                "Relation Name": "orders_2024",
                                "Plan Rows": 100,
                                "Actual Rows": 100,
                                "Actual Loops": 1,
                                "Actual Total Time": 0.55
                            }
                        ]
                    }
                ]
            }
        }
    ]

    root, _, _ = ExplainParser.parse(plan_json)
    summary = CardinalityAnalyzer.analyze_plan(root)
    alerts = DiagnosticEngine.evaluate(root)

    # All nodes have exact estimates
    assert summary.max_q_error == 1.0
    assert summary.problematic_nodes_count == 0

    # No cardinality alerts of any severity
    card_alerts = [a for a in alerts if a.category == "Cardinality Error"]
    assert len(card_alerts) == 0

def test_propagated_cardinality_error_distinction():
    """
    When an Aggregate produces an inaccurate estimate and passes it up to a Sort,
    the Sort should be identified as 'propagated' error origin, and the Aggregate as 'independent'.
    The diagnostic engine must report the Aggregate as the primary concern and mark the Sort
    as an INFO-level propagated note with is_performance_concern = False.
    """
    plan_json = [
        {
            "Plan": {
                "Node Type": "Sort",
                "Plan Rows": 100,
                "Actual Rows": 10000,
                "Actual Loops": 1,
                "Actual Total Time": 15.0,
                "Sort Method": "quicksort",
                "Sort Space Used": 512,
                "Sort Space Type": "Memory",
                "Sort Key": ["total_amount DESC"],
                "Plans": [
                    {
                        "Node Type": "Aggregate",
                        "Strategy": "Sorted",
                        "Plan Rows": 100,
                        "Actual Rows": 10000,
                        "Actual Loops": 1,
                        "Actual Total Time": 12.0,
                        "Plans": [
                            {
                                "Node Type": "Seq Scan",
                                "Relation Name": "sales",
                                "Plan Rows": 50000,
                                "Actual Rows": 50000,
                                "Actual Loops": 1,
                                "Actual Total Time": 8.0
                            }
                        ]
                    }
                ]
            }
        }
    ]

    root, _, _ = ExplainParser.parse(plan_json)
    CardinalityAnalyzer.analyze_plan(root)
    alerts = DiagnosticEngine.evaluate(root)

    sort_node = root
    agg_node = root.children[0]
    scan_node = agg_node.children[0]

    # Verify error origins
    assert scan_node.error_origin == "none"  # accurate
    assert agg_node.error_origin == "independent"  # misestimated grouping
    assert sort_node.error_origin == "propagated"
    assert sort_node.propagated_from_node_type == "Aggregate"

    # Verify diagnostics:
    # 1. Primary alert on Aggregate
    primary_alerts = [a for a in alerts if a.node_id == agg_node.node_id and a.category == "Cardinality Error"]
    assert len(primary_alerts) == 1
    assert "Primary Cardinality" in primary_alerts[0].title
    assert primary_alerts[0].is_performance_concern is True

    # 2. Informative propagated note on Sort
    prop_alerts = [a for a in alerts if a.node_id == sort_node.node_id and a.category == "Cardinality Error"]
    assert len(prop_alerts) == 1
    assert "Propagated Cardinality" in prop_alerts[0].title
    assert prop_alerts[0].severity == "INFO"
    assert prop_alerts[0].is_performance_concern is False
    assert "Inherited from Aggregate" in prop_alerts[0].title

def test_overestimation_vs_underestimation_explanations():
    """
    Verifies that underestimation explanations discuss risks of quadratic Nested Loops or undersized hash tables,
    and overestimation explanations discuss risks of rejecting index paths or forced hash/merge joins,
    and that the two are never conflated.
    """
    # 1. Severe Underestimate Plan
    under_json = [
        {
            "Plan": {
                "Node Type": "Seq Scan",
                "Relation Name": "events",
                "Plan Rows": 10,
                "Actual Rows": 5000,
                "Actual Loops": 1,
                "Actual Total Time": 10.0
            }
        }
    ]
    root_u, _, _ = ExplainParser.parse(under_json)
    CardinalityAnalyzer.analyze_plan(root_u)
    alerts_u = DiagnosticEngine.evaluate(root_u)
    card_u = [a for a in alerts_u if a.category == "Cardinality Error"][0]

    assert "Underestimate" in card_u.title
    assert "Nested Loop" in card_u.performance_impact
    assert "undersized" in card_u.performance_impact.lower() or "collision" in card_u.performance_impact.lower()
    assert "rejecting efficient index paths" not in card_u.performance_impact

    # 2. Severe Overestimate Plan
    over_json = [
        {
            "Plan": {
                "Node Type": "Seq Scan",
                "Relation Name": "events",
                "Plan Rows": 50000,
                "Actual Rows": 10,
                "Actual Loops": 1,
                "Actual Total Time": 10.0
            }
        }
    ]
    root_o, _, _ = ExplainParser.parse(over_json)
    CardinalityAnalyzer.analyze_plan(root_o)
    alerts_o = DiagnosticEngine.evaluate(root_o)
    card_o = [a for a in alerts_o if a.category == "Cardinality Error"][0]

    assert "Overestimate" in card_o.title
    assert "reject" in card_o.performance_impact.lower()
    assert "Hash or Merge" in card_o.performance_impact
    # Must NOT claim that overestimation causes quadratic nested loops!
    assert "scale quadratically" not in card_o.performance_impact

def test_context_aware_severity_small_delta_filtered():
    """
    Q-error is high (5.0x) because Est=1 and Act=5, but absolute delta is only 4 rows (< 50 rows).
    This must NOT trigger a cardinality alert.
    """
    plan_json = [
        {
            "Plan": {
                "Node Type": "Index Scan",
                "Relation Name": "users",
                "Plan Rows": 1,
                "Actual Rows": 5,
                "Actual Loops": 1,
                "Actual Total Time": 0.05
            }
        }
    ]
    root, _, _ = ExplainParser.parse(plan_json)
    CardinalityAnalyzer.analyze_plan(root)
    alerts = DiagnosticEngine.evaluate(root)

    card_alerts = [a for a in alerts if a.category == "Cardinality Error"]
    assert len(card_alerts) == 0

def test_context_aware_severity_levels():
    """
    Tests that severity scales sensibly based on runtime and discrepancy magnitude:
    - CRITICAL: Heavy runtime (>= 20% or >= 2ms) AND massive discrepancy (delta >= 2000 or Q >= 20x)
    - WARNING: Moderate runtime or delta (>= 200 rows)
    - INFO: Fast sub-ms runtime with modest delta
    """
    # Critical case
    crit_json = [
        {
            "Plan": {
                "Node Type": "Seq Scan",
                "Relation Name": "orders",
                "Plan Rows": 10,
                "Actual Rows": 10000,
                "Actual Loops": 1,
                "Actual Total Time": 15.0
            }
        }
    ]
    root_c, _, _ = ExplainParser.parse(crit_json)
    CardinalityAnalyzer.analyze_plan(root_c)
    alerts_c = DiagnosticEngine.evaluate(root_c)
    assert any(a.severity == "CRITICAL" for a in alerts_c)

    # Info case: Fast runtime (0.08 ms) and modest delta (70 rows)
    info_json = [
        {
            "Plan": {
                "Node Type": "Seq Scan",
                "Relation Name": "orders",
                "Plan Rows": 10,
                "Actual Rows": 80,
                "Actual Loops": 1,
                "Actual Total Time": 0.08
            }
        }
    ]
    root_i, _, _ = ExplainParser.parse(info_json)
    CardinalityAnalyzer.analyze_plan(root_i)
    alerts_i = DiagnosticEngine.evaluate(root_i)
    card_i = [a for a in alerts_i if a.category == "Cardinality Error"]
    assert len(card_i) == 1
    assert card_i[0].severity == "INFO"
    assert card_i[0].is_performance_concern is False

def test_optimal_sequential_scan_small_table():
    """
    A small table (<= 2500 rows, e.g. customers with 2000 rows) scanning in 0.6 ms
    must be classified as OPTIMAL (INFO level) and NOT trigger a WARNING recommending an index.
    """
    plan_json = [
        {
            "Plan": {
                "Node Type": "Seq Scan",
                "Relation Name": "customers",
                "Plan Rows": 10,
                "Actual Rows": 10,
                "Actual Loops": 1,
                "Actual Total Time": 0.60,
                "Filter": "(city = 'Austin')",
                "Rows Removed by Filter": 1990
            }
        }
    ]
    root, _, _ = ExplainParser.parse(plan_json)
    CardinalityAnalyzer.analyze_plan(root)
    alerts = DiagnosticEngine.evaluate(root)

    seq_alerts = [a for a in alerts if a.category == "Access Method"]
    assert len(seq_alerts) == 1
    assert seq_alerts[0].severity == "INFO"
    assert "Optimal for Table Size" in seq_alerts[0].title
    assert seq_alerts[0].is_performance_concern is False

def test_optimal_sequential_scan_broad_selectivity():
    """
    A sequential scan returning 40% of a table (selectivity > 15%) must be classified as OPTIMAL
    because reading pages sequentially is faster than traversing random B-Tree branches.
    """
    plan_json = [
        {
            "Plan": {
                "Node Type": "Seq Scan",
                "Relation Name": "orders",
                "Plan Rows": 20000,
                "Actual Rows": 20000,
                "Actual Loops": 1,
                "Actual Total Time": 8.0,
                "Filter": "(total_amount > 50)",
                "Rows Removed by Filter": 30000
            }
        }
    ]
    root, _, _ = ExplainParser.parse(plan_json)
    CardinalityAnalyzer.analyze_plan(root)
    alerts = DiagnosticEngine.evaluate(root)

    seq_alerts = [a for a in alerts if a.category == "Access Method"]
    assert len(seq_alerts) == 1
    assert seq_alerts[0].severity == "INFO"
    assert "Optimal" in seq_alerts[0].title

def test_suboptimal_sequential_scan_missing_index():
    """
    A sequential scan on a large table (50,000 rows) taking 15.0 ms that filters out 49,000 rows
    (selectivity 2% <= 5%) should trigger a WARNING recommending an index.
    """
    plan_json = [
        {
            "Plan": {
                "Node Type": "Seq Scan",
                "Relation Name": "order_items",
                "Plan Rows": 1000,
                "Actual Rows": 1000,
                "Actual Loops": 1,
                "Actual Total Time": 15.0,
                "Filter": "(product_id = 42)",
                "Rows Removed by Filter": 49000
            }
        }
    ]
    root, _, _ = ExplainParser.parse(plan_json)
    CardinalityAnalyzer.analyze_plan(root)
    alerts = DiagnosticEngine.evaluate(root)

    seq_alerts = [a for a in alerts if a.category == "Access Method"]
    assert len(seq_alerts) == 1
    assert seq_alerts[0].severity == "WARNING"
    assert "Selective Sequential Scan" in seq_alerts[0].title
    assert seq_alerts[0].is_performance_concern is True

def test_limit_early_termination_exclusion_from_diagnostics():
    """
    An operator early-terminated by Limit (e.g. top-N heapsort under Limit 50)
    must NOT trigger cardinality misestimate alerts.
    """
    plan_json = [
        {
            "Plan": {
                "Node Type": "Limit",
                "Plan Rows": 50,
                "Actual Rows": 50,
                "Actual Loops": 1,
                "Actual Total Time": 1.5,
                "Plans": [
                    {
                        "Node Type": "Sort",
                        "Sort Method": "top-N heapsort",
                        "Plan Rows": 5000,
                        "Actual Rows": 50,
                        "Actual Loops": 1,
                        "Actual Total Time": 1.4,
                        "Plans": [
                            {
                                "Node Type": "Seq Scan",
                                "Relation Name": "reviews",
                                "Plan Rows": 5000,
                                "Actual Rows": 5000,
                                "Actual Loops": 1,
                                "Actual Total Time": 1.2
                            }
                        ]
                    }
                ]
            }
        }
    ]
    root, _, _ = ExplainParser.parse(plan_json)
    CardinalityAnalyzer.analyze_plan(root)
    alerts = DiagnosticEngine.evaluate(root)

    # Sort node should be EARLY_TERMINATED
    sort_node = root.children[0]
    assert sort_node.q_error_status == "EARLY_TERMINATED"

    # There should be no Cardinality Error alert for the Sort node
    card_alerts = [a for a in alerts if a.node_id == sort_node.node_id and a.category == "Cardinality Error"]
    assert len(card_alerts) == 0

def test_zero_row_safe_handling():
    """
    When actual rows produced is 0, ensures no ZeroDivisionError, NaN, or crash,
    and verifies classification as NOT_COMPARABLE.
    """
    plan_json = [
        {
            "Plan": {
                "Node Type": "Seq Scan",
                "Relation Name": "inactive_accounts",
                "Plan Rows": 100,
                "Actual Rows": 0,
                "Actual Loops": 1,
                "Actual Total Time": 0.05,
                "Filter": "(status = 'purged')",
                "Rows Removed by Filter": 100
            }
        }
    ]
    root, _, _ = ExplainParser.parse(plan_json)
    summary = CardinalityAnalyzer.analyze_plan(root)
    alerts = DiagnosticEngine.evaluate(root)

    assert root.q_error_status == "NOT_COMPARABLE"
    assert root.cardinality_nature == "zero_actual"
    assert summary.zero_row_cases == 1
    # No cardinality alert should be emitted for NOT_COMPARABLE nodes
    card_alerts = [a for a in alerts if a.category == "Cardinality Error"]
    assert len(card_alerts) == 0

def test_hash_join_disk_spill_diagnostic():
    """
    Hash Join partitioning into multiple batches indicates insufficient work_mem and temporary disk spills.
    """
    plan_json = [
        {
            "Plan": {
                "Node Type": "Hash Join",
                "Hash Cond": "(o.customer_id = c.customer_id)",
                "Plan Rows": 50000,
                "Actual Rows": 50000,
                "Actual Loops": 1,
                "Actual Total Time": 45.0,
                "Plans": [
                    {
                        "Node Type": "Seq Scan",
                        "Relation Name": "orders",
                        "Plan Rows": 50000,
                        "Actual Rows": 50000,
                        "Actual Loops": 1,
                        "Actual Total Time": 10.0
                    },
                    {
                        "Node Type": "Hash",
                        "Plan Rows": 20000,
                        "Actual Rows": 20000,
                        "Actual Loops": 1,
                        "Actual Total Time": 12.0,
                        "Hash Batches": 4,
                        "Hash Buckets": 16384,
                        "Peak Memory Usage": 8192,
                        "Plans": [
                            {
                                "Node Type": "Seq Scan",
                                "Relation Name": "customers",
                                "Plan Rows": 20000,
                                "Actual Rows": 20000,
                                "Actual Loops": 1,
                                "Actual Total Time": 5.0
                            }
                        ]
                    }
                ]
            }
        }
    ]
    root, _, _ = ExplainParser.parse(plan_json)
    CardinalityAnalyzer.analyze_plan(root)
    alerts = DiagnosticEngine.evaluate(root)

    hj_alerts = [a for a in alerts if a.category == "Join Strategy" and "Hash Join Spilled to Disk" in a.title]
    assert len(hj_alerts) == 1
    assert hj_alerts[0].severity == "CRITICAL"
    assert "4 Batches" in hj_alerts[0].title

def test_nested_loop_explosion_diagnostic():
    """
    Nested Loop whose inner child executes 500 times with non-trivial runtime
    should trigger an iteration explosion diagnostic.
    """
    plan_json = [
        {
            "Plan": {
                "Node Type": "Nested Loop",
                "Join Type": "Inner",
                "Plan Rows": 500,
                "Actual Rows": 500,
                "Actual Loops": 1,
                "Actual Total Time": 25.0,
                "Plans": [
                    {
                        "Node Type": "Seq Scan",
                        "Relation Name": "outer_tbl",
                        "Plan Rows": 500,
                        "Actual Rows": 500,
                        "Actual Loops": 1,
                        "Actual Total Time": 1.0
                    },
                    {
                        "Node Type": "Index Scan",
                        "Relation Name": "inner_tbl",
                        "Plan Rows": 1,
                        "Actual Rows": 1,
                        "Actual Loops": 500,
                        "Actual Total Time": 22.0
                    }
                ]
            }
        }
    ]
    root, _, _ = ExplainParser.parse(plan_json)
    CardinalityAnalyzer.analyze_plan(root)
    alerts = DiagnosticEngine.evaluate(root)

    nl_alerts = [a for a in alerts if a.category == "Join Strategy" and "Nested Loop" in a.title]
    assert len(nl_alerts) == 1
    assert "500 Inner Loops" in nl_alerts[0].title

def test_merge_join_dual_sorts_diagnostic():
    """
    Merge Join with two explicit Sort children consuming >= 20% runtime
    should trigger a dual sort diagnostic.
    """
    plan_json = [
        {
            "Plan": {
                "Node Type": "Merge Join",
                "Merge Cond": "(a.id = b.id)",
                "Plan Rows": 1000,
                "Actual Rows": 1000,
                "Actual Loops": 1,
                "Actual Total Time": 10.0,
                "Plans": [
                    {
                        "Node Type": "Sort",
                        "Sort Key": ["a.id"],
                        "Plan Rows": 1000,
                        "Actual Rows": 1000,
                        "Actual Loops": 1,
                        "Actual Total Time": 3.0,
                        "Plans": [
                            {
                                "Node Type": "Seq Scan",
                                "Relation Name": "table_a",
                                "Plan Rows": 1000,
                                "Actual Rows": 1000,
                                "Actual Loops": 1,
                                "Actual Total Time": 0.5
                            }
                        ]
                    },
                    {
                        "Node Type": "Sort",
                        "Sort Key": ["b.id"],
                        "Plan Rows": 1000,
                        "Actual Rows": 1000,
                        "Actual Loops": 1,
                        "Actual Total Time": 3.5,
                        "Plans": [
                            {
                                "Node Type": "Seq Scan",
                                "Relation Name": "table_b",
                                "Plan Rows": 1000,
                                "Actual Rows": 1000,
                                "Actual Loops": 1,
                                "Actual Total Time": 0.5
                            }
                        ]
                    }
                ]
            }
        }
    ]
    root, _, _ = ExplainParser.parse(plan_json)
    CardinalityAnalyzer.analyze_plan(root)
    alerts = DiagnosticEngine.evaluate(root)

    mj_alerts = [a for a in alerts if a.category == "Join Strategy" and "Dual Explicit Sorts" in a.title]
    assert len(mj_alerts) == 1
    assert mj_alerts[0].severity == "WARNING"

def test_correlated_subplan_diagnostic():
    """
    Node with parent_relationship='SubPlan' executed > 50 loops with runtime >= 2ms
    should trigger a correlated subquery overhead diagnostic.
    """
    plan_json = [
        {
            "Plan": {
                "Node Type": "Seq Scan",
                "Relation Name": "departments",
                "Plan Rows": 100,
                "Actual Rows": 100,
                "Actual Loops": 1,
                "Actual Total Time": 20.0,
                "Plans": [
                    {
                        "Node Type": "Aggregate",
                        "Strategy": "Plain",
                        "Parent Relationship": "SubPlan",
                        "Subplan Name": "SubPlan 1",
                        "Plan Rows": 1,
                        "Actual Rows": 1,
                        "Actual Loops": 100,
                        "Actual Total Time": 18.0,
                        "Plans": [
                            {
                                "Node Type": "Index Scan",
                                "Relation Name": "employees",
                                "Plan Rows": 5,
                                "Actual Rows": 5,
                                "Actual Loops": 100,
                                "Actual Total Time": 16.0
                            }
                        ]
                    }
                ]
            }
        }
    ]
    root, _, _ = ExplainParser.parse(plan_json)
    CardinalityAnalyzer.analyze_plan(root)
    alerts = DiagnosticEngine.evaluate(root)

    sub_alerts = [a for a in alerts if a.category == "Subquery & CTE"]
    assert len(sub_alerts) == 1
    assert "Correlated Subquery Overhead" in sub_alerts[0].title
    assert "100 Executions" in sub_alerts[0].title
