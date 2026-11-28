import pytest
from app.services.explain_parser import ExplainParser
from app.services.cardinality_analyzer import CardinalityAnalyzer
from app.services.benchmark_engine import BenchmarkEngine
from app.services.recommendation_engine import RecommendationEngine
from app.models.schemas import CandidateEvaluationResult, CandidatePlan

def test_limit_early_termination_classification():
    # An index scan under a Limit that satisfied its quota
    limit_plan = [
        {
            "Plan": {
                "Node Type": "Limit",
                "Plan Rows": 10,
                "Actual Rows": 10.0,
                "Actual Loops": 1,
                "Plans": [
                    {
                        "Node Type": "Seq Scan",
                        "Relation Name": "reviews",
                        "Plan Rows": 10000,
                        "Actual Rows": 10.0,
                        "Actual Loops": 1
                    }
                ]
            }
        }
    ]
    root, _, _ = ExplainParser.parse(limit_plan)
    summary = CardinalityAnalyzer.analyze_plan(root)

    limit_node = root
    scan_node = root.children[0]

    # Limit node itself is VALID
    assert limit_node.q_error_status == "VALID"
    # Child Seq Scan was stopped early by parent Limit
    assert scan_node.q_error_status == "EARLY_TERMINATED"
    assert "parent Limit" in (scan_node.q_error_exclusion_reason or "")
    # Summary should exclude early terminated node so max_q_error is NOT 1000x!
    assert summary.max_q_error == 1.0
    assert summary.early_terminated_nodes_count == 1
    assert summary.valid_nodes_count == 1

def test_top_n_sort_classification():
    # Sort with top-N heapsort under Limit
    sort_plan = [
        {
            "Plan": {
                "Node Type": "Limit",
                "Plan Rows": 20,
                "Actual Rows": 20.0,
                "Actual Loops": 1,
                "Plans": [
                    {
                        "Node Type": "Sort",
                        "Sort Method": "top-N heapsort",
                        "Plan Rows": 500,
                        "Actual Rows": 20.0,
                        "Actual Loops": 1,
                        "Plans": [
                            {
                                "Node Type": "Hash Join",
                                "Plan Rows": 500,
                                "Actual Rows": 450.0,
                                "Actual Loops": 1
                            }
                        ]
                    }
                ]
            }
        }
    ]
    root, _, _ = ExplainParser.parse(sort_plan)
    summary = CardinalityAnalyzer.analyze_plan(root)

    sort_node = root.children[0]
    hash_node = sort_node.children[0]

    # Sort node output is capped by Limit
    assert sort_node.q_error_status == "EARLY_TERMINATED"
    # Child Hash Join had to run to completion to feed the heapsort
    assert hash_node.q_error_status == "VALID"
    # Summary max Q-error should be 500/450 = 1.11x, NOT 500/20 = 25x!
    assert summary.max_q_error == pytest.approx(1.11, abs=0.05)

def test_benchmarking_stats_and_iqr():
    # Verify IQR and percentile calculations
    exec_times = [10.0, 10.2, 10.5, 10.8, 11.0, 11.2, 11.5, 12.0]
    stats = BenchmarkEngine._calculate_stats(exec_times, [0.5] * len(exec_times))
    assert stats["median"] == pytest.approx(10.9, abs=0.2)
    assert stats["min"] == 10.0
    assert stats["max"] == 12.0
    assert stats["iqr"] > 0.0

def test_inconclusive_recommendation_when_within_noise():
    # Baseline: 10.0 ms, IQR = 0.8 ms
    # Candidate: 9.8 ms (speedup 1.02x), IQR = 0.9 ms -> Within noise!
    cand_eval = CandidateEvaluationResult(
        candidate_id="cand_test",
        name="Candidate Test",
        planner_settings={"enable_nestloop": "off"},
        execution_times_ms=[9.8] * 20,
        median_time_ms=9.8,
        mean_time_ms=9.8,
        min_time_ms=9.0,
        max_time_ms=10.5,
        std_dev_ms=0.5,
        iqr_ms=0.9,
        q25_ms=9.3,
        q75_ms=10.2,
        speedup=1.02,
        is_statistically_significant=False,
        significance_note="Inconclusive",
        equivalent_result=True,
        equivalence_details="Verified equivalent",
        status="inconclusive"
    )

    rec = RecommendationEngine.generate_recommendation(
        baseline_median_ms=10.0,
        baseline_iqr_ms=0.8,
        baseline_std_dev_ms=0.5,
        evaluations=[cand_eval],
        perform_regression_check=False
    )

    assert rec.is_recommended is False
    assert rec.confidence == "INCONCLUSIVE"
    assert "Inconclusive" in rec.recommendation_title
