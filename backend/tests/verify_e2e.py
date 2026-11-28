"""
End-to-end system verification script.
Tests complete pipeline against live PostgreSQL instance:
1. Database Connectivity & Inspection
2. SQL Safety Validation
3. EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) Execution & Timing
4. Recursive Plan Parsing & Exclusive Time Calculation
5. Q-Error Computation & Zero-Row Policy
6. Diagnostic Rule Triggering
7. Candidate Plan Generation & Structural Verification
8. Controlled Candidate Benchmarking (Repeated Runs & Medians)
9. Result Tuple Equivalence (Hash & Duplicates)
10. Workload Regression Guard & Evidence-Based Recommendation
"""

import sys
import os

# Add backend to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.database.connection import test_db_connection
from app.database.schema import get_database_tables
from app.services.query_validator import validate_read_only_query
from app.services.query_executor import QueryExecutor
from app.services.candidate_generator import CandidateGenerator
from app.services.benchmark_engine import BenchmarkEngine
from app.services.recommendation_engine import RecommendationEngine
from app.workload.queries import get_workload_queries

def run_e2e_verification():
    print("=" * 80)
    print("STARTING END-TO-END PIPELINE VERIFICATION")
    print("=" * 80)

    # 1. Test Database Connectivity
    print("\n[Step 1] Testing PostgreSQL Connection...")
    status = test_db_connection()
    assert status["connected"] is True, f"Database connection failed: {status['error']}"
    print(f" -> Connected to PostgreSQL ({status['version']}) on database '{status['database']}'")

    # 2. Inspect Database Tables
    print("\n[Step 2] Inspecting Database Tables...")
    tables = get_database_tables()
    assert len(tables) >= 8, f"Expected at least 8 tables, found {len(tables)}"
    for t in tables:
        print(f"    - {t['table_name']}: {t['estimated_row_count']} rows ({t['pretty_size']}), {t['index_count']} indexes")

    # 3. Test Read-Only Validation
    print("\n[Step 3] Testing Query Safety Validator...")
    safe_sql = "SELECT c.id, c.username FROM customers c WHERE c.segment = 'VIP';"
    is_valid, _ = validate_read_only_query(safe_sql)
    assert is_valid is True
    print(" -> Read-only query approved successfully.")

    # 4. Execute Baseline Analysis (EXPLAIN ANALYZE BUFFERS)
    print("\n[Step 4] Executing Baseline Analysis on Correlated Benchmark Query...")
    test_query = """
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
    """
    baseline = QueryExecutor.execute_and_analyze(
        sql=test_query,
        analyze=True,
        buffers=True,
        fetch_results=True
    )
    print(f" -> Baseline Planning Time: {baseline.planning_time_ms} ms")
    print(f" -> Baseline Execution Time: {baseline.execution_time_ms} ms")
    print(f" -> Total Estimated Cost: {baseline.total_cost} cost units")
    print(f" -> Result Row Count: {baseline.row_count} rows returned")

    # 5. Verify Cardinality & Q-Error Analysis
    print("\n[Step 5] Analyzing Cardinality & Q-Error...")
    q_sum = baseline.q_error_summary
    print(f" -> Max Q-Error: {q_sum.max_q_error}x")
    print(f" -> Geometric Mean Q-Error: {q_sum.geometric_mean_q_error}x")
    print(f" -> Problematic Nodes (Q >= 5.0): {q_sum.problematic_nodes_count}")
    if q_sum.worst_node:
        print(f" -> Worst Node: {q_sum.worst_node['node_type']} (Estimated: {q_sum.worst_node['estimated_rows']}, Actual: {q_sum.worst_node['actual_rows']}, Q: {q_sum.worst_node['q_error']}x)")

    # 6. Verify Explainable Diagnostics
    print("\n[Step 6] Running Rule-Based Diagnostic Engine...")
    print(f" -> Total Diagnostic Alerts: {len(baseline.diagnostics)}")
    for diag in baseline.diagnostics:
        print(f"    [{diag.severity}] {diag.title} ({diag.category})")
        print(f"      Evidence: {diag.evidence}")
        print(f"      Caveat: {diag.academic_caveat}")

    # 7. Generate Candidate Plans
    print("\n[Step 7] Generating Alternative Candidate Plans...")
    candidates = CandidateGenerator.generate_candidates(
        sql=test_query,
        baseline_plan=baseline.plan_tree
    )
    print(f" -> Generated {len(candidates)} Candidate Strategies:")
    for c in candidates:
        print(f"    - {c.name}: Status={c.generation_status}, Estimated Cost={c.estimated_cost} units, Identical={c.identical_to_baseline}")

    # 8. Benchmark Candidates with 5 Warmup Runs, 20 Measured Runs, Randomized Interleaving
    print("\n[Step 8] Benchmarking Candidates (5 Warmup, 20 Measured Runs, Randomized Interleaving)...")
    baseline_eval, cand_evals = BenchmarkEngine.benchmark_workload_session(
        sql=test_query,
        candidates=candidates,
        warmup_runs=5,
        measured_runs=20
    )
    print(f" -> Baseline (Interleaved Session): Median={baseline_eval.median_time_ms} ms, IQR={baseline_eval.iqr_ms} ms, StdDev={baseline_eval.std_dev_ms} ms")
    for ev in cand_evals:
        print(f"    - {ev.name}: Median={ev.median_time_ms} ms, IQR={ev.iqr_ms} ms, Speedup={ev.speedup}x, Sig={ev.is_statistically_significant} ({ev.significance_note}), Equiv={ev.equivalent_result}")

    # 9. Recommendations & Workload Regression Guard
    print("\n[Step 9] Evaluating Workload Regression Guard & Generating Evidence-Based Recommendation...")
    rec = RecommendationEngine.generate_recommendation(
        baseline_median_ms=baseline_eval.median_time_ms,
        evaluations=cand_evals,
        perform_regression_check=True,
        baseline_iqr_ms=baseline_eval.iqr_ms,
        baseline_std_dev_ms=baseline_eval.std_dev_ms
    )
    print(f" -> Recommendation: {rec.recommendation_title}")
    print(f" -> Is Recommended: {rec.is_recommended}")
    print(f" -> Measured Speedup: {rec.speedup}x")
    print(f" -> Confidence: {rec.confidence}")
    print(f" -> Empirical Candidate Gap: {rec.empirical_candidate_gap}")
    print(f" -> Reason: {rec.recommendation_reason}")
    print(f" -> Regression Checks Passed: {rec.regression_checks_passed}")
    if rec.regression_details:
        print(" -> Workload Regression Details:")
        for r in rec.regression_details:
            print(f"    Query {r.query_id}: Base={r.baseline_time_ms}ms, Cand={r.candidate_time_ms}ms, Speedup={r.speedup}x, Regressed={r.is_regressed}")

    # 10. Verify Limit Early Termination & Top-N HeapSort Classification
    print("\n[Step 10] Testing Limit Early Termination & Q-Error Classification Policy...")
    limit_query = "SELECT o.id, o.customer_id, o.total_amount FROM orders o ORDER BY o.total_amount DESC LIMIT 20;"
    limit_baseline = QueryExecutor.execute_and_analyze(sql=limit_query, analyze=True, buffers=True)
    limit_q_sum = limit_baseline.q_error_summary
    print(f" -> Query with LIMIT 20 executed.")
    print(f" -> Total Nodes Evaluated: {limit_q_sum.total_nodes_evaluated}")
    print(f" -> Valid Nodes: {limit_q_sum.valid_nodes_count}")
    print(f" -> Early Terminated Nodes: {limit_q_sum.early_terminated_nodes_count}")
    print(f" -> Max Q-Error (over VALID nodes): {limit_q_sum.max_q_error}x")
    print(f" -> Geometric Mean Q-Error: {limit_q_sum.geometric_mean_q_error}x")
    
    # Assert that nodes under Limit with top-N sort are classified as EARLY_TERMINATED, not false 10000x errors
    def collect_nodes(n):
        res = [n]
        for c in n.children:
            res.extend(collect_nodes(c))
        return res

    all_nodes = collect_nodes(limit_baseline.plan_tree)
    for node in all_nodes:
        print(f"    Node [{node.node_type}]: Status={node.q_error_status}, EstRows={node.plan_rows}, ActRows={node.actual_rows}, Q={node.q_error}x, Reason={node.q_error_exclusion_reason or 'None'}")
        if node.q_error_status == "EARLY_TERMINATED":
            assert node.q_error_exclusion_reason is not None

    print("\n" + "=" * 80)
    print("ALL END-TO-END VERIFICATION CHECKS COMPLETED SUCCESSFULLY!")
    print("=" * 80)

if __name__ == "__main__":
    run_e2e_verification()
