from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
from datetime import datetime, timezone
import uuid

from ...models.schemas import WorkloadQuery, WorkloadBenchmarkRunResult
from ...workload.queries import get_workload_queries, get_query_by_id
from ...services.query_executor import QueryExecutor
from ...services.candidate_generator import CandidateGenerator
from ...services.benchmark_engine import BenchmarkEngine
from ...services.recommendation_engine import RecommendationEngine

router = APIRouter(prefix="/workload", tags=["workload"])

class RunWorkloadRequest(BaseModel):
    query_ids: Optional[List[str]] = None
    repetitions: int = 5
    timeout_ms: Optional[int] = 10000

@router.get("/queries", response_model=List[WorkloadQuery])
def list_workload_queries():
    return get_workload_queries()

@router.get("/queries/{query_id}", response_model=WorkloadQuery)
def get_query(query_id: str):
    try:
        return get_query_by_id(query_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

@router.post("/run", response_model=WorkloadBenchmarkRunResult)
def run_workload_benchmark(req: RunWorkloadRequest):
    """
    Executes the benchmark suite across selected or all workload queries.
    Measures baseline vs candidate execution times, speedup, and recommendations.
    """
    all_queries = get_workload_queries()
    if req.query_ids:
        active_ids = {qid.upper() for qid in req.query_ids}
        selected = [q for q in all_queries if q.id.upper() in active_ids]
    else:
        selected = all_queries

    benchmark_id = f"bench_{uuid.uuid4().hex[:8]}"
    query_results: List[Dict[str, Any]] = []
    total_base_time = 0.0
    total_opt_time = 0.0

    for q in selected:
        try:
            # Baseline analysis
            base_res = QueryExecutor.execute_and_analyze(
                sql=q.sql,
                timeout_ms=req.timeout_ms,
                analyze=True,
                buffers=True,
                fetch_results=True
            )

            # Generate candidates
            candidates = CandidateGenerator.generate_candidates(
                sql=q.sql,
                baseline_plan=base_res.plan_tree,
                timeout_ms=req.timeout_ms
            )

            # Benchmark baseline and candidates under identical conditions
            base_eval, cand_evals = BenchmarkEngine.benchmark_workload_session(
                sql=q.sql,
                candidates=candidates,
                warmup_runs=2,
                measured_runs=max(3, req.repetitions),
                timeout_ms=req.timeout_ms
            )

            base_time = base_eval.median_time_ms
            total_base_time += base_time

            # Generate recommendation
            rec = RecommendationEngine.generate_recommendation(
                baseline_median_ms=base_time,
                evaluations=cand_evals,
                perform_regression_check=False,
                baseline_iqr_ms=base_eval.iqr_ms,
                baseline_std_dev_ms=base_eval.std_dev_ms
            )

            fastest_ms = rec.fastest_candidate_time_ms if rec.is_recommended and rec.fastest_candidate_time_ms else base_time
            total_opt_time += fastest_ms

            query_results.append({
                "query_id": q.id,
                "name": q.name,
                "category": q.category,
                "baseline_time_ms": round(base_time, 2),
                "optimized_time_ms": round(fastest_ms, 2),
                "speedup": round(base_time / max(0.001, fastest_ms), 2),
                "max_q_error": base_res.q_error_summary.max_q_error,
                "diagnostics_count": len(base_res.diagnostics),
                "recommended_candidate": rec.fastest_candidate_name if rec.is_recommended else "PostgreSQL Default",
                "is_improved": rec.is_recommended
            })
        except Exception as e:
            query_results.append({
                "query_id": q.id,
                "name": q.name,
                "category": q.category,
                "baseline_time_ms": 0.0,
                "optimized_time_ms": 0.0,
                "speedup": 1.0,
                "max_q_error": 1.0,
                "diagnostics_count": 0,
                "recommended_candidate": "Error",
                "is_improved": False,
                "error": str(e)
            })

    overall_speedup = round(total_base_time / max(0.001, total_opt_time), 2) if total_opt_time > 0 else 1.0

    return WorkloadBenchmarkRunResult(
        benchmark_id=benchmark_id,
        timestamp=datetime.now(timezone.utc).isoformat(),
        total_queries=len(selected),
        completed_queries=len(query_results),
        queries=query_results,
        total_baseline_ms=round(total_base_time, 2),
        total_optimized_ms=round(total_opt_time, 2),
        overall_speedup=overall_speedup
    )
