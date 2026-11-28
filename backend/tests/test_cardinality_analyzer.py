import pytest
from app.services.cardinality_analyzer import CardinalityAnalyzer
from app.services.explain_parser import ExplainParser

def test_q_error_exact():
    q, nature = CardinalityAnalyzer.compute_q_error(500.0, 500.0)
    assert q == 1.0
    assert nature == "exact"

def test_q_error_underestimate():
    # E=500, A=2000 -> Q = 2000 / 500 = 4.0
    q, nature = CardinalityAnalyzer.compute_q_error(500.0, 2000.0)
    assert q == 4.0
    assert nature == "underestimated"

def test_q_error_overestimate():
    # E=8000, A=2000 -> Q = 8000 / 2000 = 4.0
    q, nature = CardinalityAnalyzer.compute_q_error(8000.0, 2000.0)
    assert q == 4.0
    assert nature == "overestimated"

def test_q_error_zero_handling():
    # When actual is 0: Q = max(E, 1.0)
    q1, nature1 = CardinalityAnalyzer.compute_q_error(25.0, 0.0)
    assert q1 == 25.0
    assert nature1 == "zero_actual"

    # When estimated is 0: Q = max(A, 1.0)
    q2, nature2 = CardinalityAnalyzer.compute_q_error(0.0, 100.0)
    assert q2 == 100.0
    assert nature2 == "zero_estimated"

    # When both are 0
    q3, nature3 = CardinalityAnalyzer.compute_q_error(0.0, 0.0)
    assert q3 == 1.0
    assert nature3 == "exact"

def test_plan_tree_cardinality_summary():
    sample_plan = [
        {
            "Plan": {
                "Node Type": "Nested Loop",
                "Plan Rows": 10,
                "Actual Rows": 100, # Q = 10.0
                "Actual Loops": 1,
                "Plans": [
                    {
                        "Node Type": "Seq Scan",
                        "Plan Rows": 50,
                        "Actual Rows": 50, # Q = 1.0
                        "Actual Loops": 1
                    }
                ]
            }
        }
    ]
    root, _, _ = ExplainParser.parse(sample_plan)
    summary = CardinalityAnalyzer.analyze_plan(root)
    assert summary.max_q_error == 10.0
    assert summary.problematic_nodes_count == 1
    assert summary.worst_node["node_type"] == "Nested Loop"
    assert summary.worst_node["cardinality_nature"] == "underestimated"
