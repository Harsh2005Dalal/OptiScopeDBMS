import pytest
from app.services.explain_parser import ExplainParser

SAMPLE_EXPLAIN_JSON = [
    {
        "Plan": {
            "Node Type": "Hash Join",
            "Startup Cost": 12.50,
            "Total Cost": 85.40,
            "Plan Rows": 150,
            "Plan Width": 32,
            "Actual Startup Time": 0.450,
            "Actual Total Time": 2.100,
            "Actual Rows": 200,
            "Actual Loops": 1,
            "Hash Cond": "(o.customer_id = c.id)",
            "Plans": [
                {
                    "Node Type": "Seq Scan",
                    "Relation Name": "orders",
                    "Alias": "o",
                    "Startup Cost": 0.00,
                    "Total Cost": 45.00,
                    "Plan Rows": 500,
                    "Plan Width": 16,
                    "Actual Startup Time": 0.050,
                    "Actual Total Time": 0.900,
                    "Actual Rows": 500,
                    "Actual Loops": 1,
                    "Filter": "(total_amount > 100.0)",
                    "Rows Removed by Filter": 1200
                },
                {
                    "Node Type": "Hash",
                    "Startup Cost": 8.00,
                    "Total Cost": 8.00,
                    "Plan Rows": 50,
                    "Plan Width": 16,
                    "Actual Startup Time": 0.300,
                    "Actual Total Time": 0.300,
                    "Actual Rows": 50,
                    "Actual Loops": 1,
                    "Plans": [
                        {
                            "Node Type": "Seq Scan",
                            "Relation Name": "customers",
                            "Alias": "c",
                            "Startup Cost": 0.00,
                            "Total Cost": 8.00,
                            "Plan Rows": 50,
                            "Plan Width": 16,
                            "Actual Startup Time": 0.020,
                            "Actual Total Time": 0.250,
                            "Actual Rows": 50,
                            "Actual Loops": 1
                        }
                    ]
                }
            ]
        },
        "Planning Time": 0.150,
        "Execution Time": 2.250
    }
]

def test_explain_parser_structure():
    root, p_time, e_time = ExplainParser.parse(SAMPLE_EXPLAIN_JSON)
    assert p_time == 0.150
    assert e_time == 2.250
    assert root.node_type == "Hash Join"
    assert root.plan_rows == 150
    assert root.actual_rows == 200
    assert len(root.children) == 2

    child0 = root.children[0]
    assert child0.node_type == "Seq Scan"
    assert child0.relation_name == "orders"
    assert child0.rows_removed_by_filter == 1200

def test_exclusive_time_calculation():
    root, _, _ = ExplainParser.parse(SAMPLE_EXPLAIN_JSON)
    # root inclusive time = 2.100 * 1 = 2.100
    # children inclusive times: child0 = 0.900, child1 = 0.300
    # exclusive time for root = 2.100 - (0.900 + 0.300) = 0.900
    assert root.exclusive_time == pytest.approx(0.900, abs=0.01)

def test_plan_signature():
    root, _, _ = ExplainParser.parse(SAMPLE_EXPLAIN_JSON)
    sig = ExplainParser.get_plan_signature(root)
    assert "Hash Join" in sig
    assert "Seq Scan:orders" in sig
    assert "Seq Scan:customers" in sig
