import pytest
from app.services.explain_parser import ExplainParser
from app.services.cardinality_analyzer import CardinalityAnalyzer
from app.services.diagnostic_engine import DiagnosticEngine

def test_selective_seq_scan_diagnostic():
    plan_json = [
        {
            "Plan": {
                "Node Type": "Seq Scan",
                "Relation Name": "customers",
                "Plan Rows": 10,
                "Actual Rows": 10,
                "Actual Loops": 1,
                "Filter": "(city = 'Austin')",
                "Rows Removed by Filter": 5000
            }
        }
    ]
    root, _, _ = ExplainParser.parse(plan_json)
    CardinalityAnalyzer.analyze_plan(root)
    alerts = DiagnosticEngine.evaluate(root)

    seq_alerts = [a for a in alerts if a.category == "Access Method"]
    assert len(seq_alerts) == 1
    assert "Selective Sequential Scan" in seq_alerts[0].title
    assert "5,000" in seq_alerts[0].title or "5,000" in seq_alerts[0].evidence
    assert seq_alerts[0].academic_caveat is not None

def test_sort_disk_spill_diagnostic():
    plan_json = [
        {
            "Plan": {
                "Node Type": "Sort",
                "Plan Rows": 5000,
                "Actual Rows": 5000,
                "Actual Loops": 1,
                "Sort Method": "external merge",
                "Sort Space Used": 12500,
                "Sort Space Type": "Disk",
                "Sort Key": ["total_amount DESC"]
            }
        }
    ]
    root, _, _ = ExplainParser.parse(plan_json)
    CardinalityAnalyzer.analyze_plan(root)
    alerts = DiagnosticEngine.evaluate(root)

    sort_alerts = [a for a in alerts if a.category == "Sorting & Memory"]
    assert len(sort_alerts) == 1
    assert "Spilled to Disk" in sort_alerts[0].title
    assert sort_alerts[0].severity == "CRITICAL"
