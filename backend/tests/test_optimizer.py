import pytest
from app.services.query_executor import QueryExecutor
from app.services.candidate_generator import CandidateGenerator
from app.services.benchmark_engine import BenchmarkEngine
from app.services.recommendation_engine import RecommendationEngine
from app.models.schemas import CandidateEvaluationResult

def test_candidate_generation_and_verification():
    sql = "SELECT c.id, o.id FROM customers c JOIN orders o ON c.id = o.customer_id WHERE c.segment = 'VIP' LIMIT 10;"
    base = QueryExecutor.execute_and_analyze(sql=sql, analyze=False, buffers=False, fetch_results=False)
    candidates = CandidateGenerator.generate_candidates(sql=sql, baseline_plan=base.plan_tree)

    assert len(candidates) > 0
    # Verify candidate generation accurately tags identical vs modified plans
    statuses = {c.generation_status for c in candidates}
    assert "success" in statuses or "identical" in statuses

def test_recommendation_logic_speedup():
    evals = [
        CandidateEvaluationResult(
            candidate_id="cand_hash_join",
            name="Force Hash Join Strategy",
            planner_settings={"enable_nestloop": "off"},
            execution_times_ms=[12.0, 10.0, 11.0],
            median_time_ms=11.0,
            min_time_ms=10.0,
            max_time_ms=12.0,
            std_dev_ms=1.0,
            speedup=2.27, # Baseline 25ms / Candidate 11ms = 2.27x speedup
            equivalent_result=True,
            equivalence_details="Verified equivalent: 50 rows match",
            status="success"
        )
    ]
    rec = RecommendationEngine.generate_recommendation(
        baseline_median_ms=25.0,
        evaluations=evals,
        perform_regression_check=False
    )
    assert rec.is_recommended is True
    assert rec.speedup == 2.27
    assert "Recommend" in rec.recommendation_title
    assert rec.fastest_candidate_id == "cand_hash_join"

def test_recommendation_logic_reject_slower():
    evals = [
        CandidateEvaluationResult(
            candidate_id="cand_nestloop",
            name="Force Nested Loop Strategy",
            planner_settings={"enable_hashjoin": "off"},
            execution_times_ms=[50.0, 52.0, 51.0],
            median_time_ms=51.0,
            min_time_ms=50.0,
            max_time_ms=52.0,
            std_dev_ms=1.0,
            speedup=0.49, # Slower than 25ms baseline
            equivalent_result=True,
            equivalence_details="Verified equivalent",
            status="success"
        )
    ]
    rec = RecommendationEngine.generate_recommendation(
        baseline_median_ms=25.0,
        evaluations=evals,
        perform_regression_check=False
    )
    assert rec.is_recommended is False
    assert "Retain Default PostgreSQL Plan" in rec.recommendation_title
    assert len(rec.rejected_candidates) == 1
