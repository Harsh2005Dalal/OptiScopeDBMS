from typing import List, Dict, Tuple
from ..database.connection import get_db_connection
from .query_validator import validate_read_only_query
from ..models.schemas import WorkloadRegressionResult
from ..workload.queries import get_workload_queries
from ..config import settings

class RegressionGuard:
    """
    Evaluates candidate planner configurations against the workload suite to guard
    against regressions. An optimization is rejected if any workload query slows down
    beyond the configured regression threshold.
    """

    @classmethod
    def evaluate_candidate_workload_regression(
        cls,
        candidate_settings: Dict[str, str],
        queries_to_test: int = 5,
        threshold_percent: float = None
    ) -> Tuple[bool, List[WorkloadRegressionResult]]:
        effective_threshold = threshold_percent if threshold_percent is not None else settings.REGRESSION_THRESHOLD_PERCENT
        workload = get_workload_queries()[:queries_to_test]
        results: List[WorkloadRegressionResult] = []
        any_regressed = False

        for q in workload:
            sql = q.sql
            validate_read_only_query(sql)

            # 1. Measure baseline execution time
            base_time = cls._measure_query_time(sql, planner_settings=None)

            # 2. Measure candidate execution time with proposed planner settings
            cand_time = cls._measure_query_time(sql, planner_settings=candidate_settings)

            # Calculate speedup & regression
            speedup = round(base_time / max(0.001, cand_time), 3)
            
            if cand_time > base_time:
                regress_pct = round(((cand_time - base_time) / base_time) * 100.0, 1)
            else:
                regress_pct = round(-((base_time - cand_time) / base_time) * 100.0, 1)

            is_regressed = regress_pct > effective_threshold
            if is_regressed:
                any_regressed = True

            results.append(WorkloadRegressionResult(
                query_id=q.id,
                query_name=q.name,
                baseline_time_ms=round(base_time, 2),
                candidate_time_ms=round(cand_time, 2),
                speedup=speedup,
                regression_percent=regress_pct,
                is_regressed=is_regressed
            ))

        checks_passed = not any_regressed
        return checks_passed, results

    @classmethod
    def _measure_query_time(cls, sql: str, planner_settings: Dict[str, str] = None) -> float:
        try:
            with get_db_connection(timeout_ms=10000, read_only=True, planner_settings=planner_settings) as conn:
                with conn.cursor() as cur:
                    cur.execute(f"EXPLAIN (ANALYZE, FORMAT JSON) {sql}")
                    row = cur.fetchone()
                    if row and row[0]:
                        return float(row[0][0].get("Execution Time", 1.0))
            return 1.0
        except Exception:
            return 9999.0 # On failure/timeout, report high time to reflect regression
