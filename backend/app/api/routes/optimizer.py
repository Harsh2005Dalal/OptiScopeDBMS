from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
from ...models.schemas import (
    CandidatePlan,
    CandidateEvaluationResult,
    OptimizationRecommendation,
    ParsedPlanNode
)
from ...services.query_executor import QueryExecutor
from ...services.candidate_generator import CandidateGenerator
from ...services.benchmark_engine import BenchmarkEngine
from ...services.recommendation_engine import RecommendationEngine
from ...services.query_validator import validate_read_only_query, QueryValidationError

router = APIRouter(prefix="/optimizer", tags=["optimizer"])

class CandidateGenerateRequest(BaseModel):
    query: str
    timeout_ms: Optional[int] = None

class CandidateEvaluateRequest(BaseModel):
    query: str
    candidates: List[CandidatePlan]
    warmup_runs: int = 5
    measured_runs: int = 20
    timeout_ms: Optional[int] = None

class RecommendationRequest(BaseModel):
    baseline_median_ms: float
    baseline_iqr_ms: float = 0.0
    baseline_std_dev_ms: float = 0.0
    evaluations: List[CandidateEvaluationResult]
    perform_regression_check: bool = True

@router.post("/candidates", response_model=List[CandidatePlan])
def generate_candidates(req: CandidateGenerateRequest):
    try:
        validate_read_only_query(req.query)
        # Execute baseline to get plan structure
        baseline_res = QueryExecutor.execute_and_analyze(
            sql=req.query,
            timeout_ms=req.timeout_ms,
            analyze=False,
            buffers=False,
            fetch_results=False
        )
        candidates = CandidateGenerator.generate_candidates(
            sql=req.query,
            baseline_plan=baseline_res.plan_tree,
            timeout_ms=req.timeout_ms
        )
        return candidates
    except QueryValidationError as qve:
        raise HTTPException(status_code=400, detail=str(qve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/evaluate", response_model=List[CandidateEvaluationResult])
def evaluate_candidates(req: CandidateEvaluateRequest):
    """
    Executes controlled benchmarking of Baseline and Candidate execution plans
    under identical conditions with configurable warmup runs (default 5),
    measured runs (default 20), and randomized interleaved execution order.
    Returns: [BaselineEvaluation, ...CandidateEvaluations]
    """
    try:
        validate_read_only_query(req.query)
        baseline_eval, cand_evals = BenchmarkEngine.benchmark_workload_session(
            sql=req.query,
            candidates=req.candidates,
            warmup_runs=req.warmup_runs,
            measured_runs=req.measured_runs,
            timeout_ms=req.timeout_ms
        )
        # Return baseline evaluation as the first entry, followed by candidate evaluations
        return [baseline_eval, *cand_evals]
    except QueryValidationError as qve:
        raise HTTPException(status_code=400, detail=str(qve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/recommend", response_model=OptimizationRecommendation)
def get_recommendation(req: RecommendationRequest):
    try:
        recommendation = RecommendationEngine.generate_recommendation(
            baseline_median_ms=req.baseline_median_ms,
            baseline_iqr_ms=req.baseline_iqr_ms,
            baseline_std_dev_ms=req.baseline_std_dev_ms,
            evaluations=req.evaluations,
            perform_regression_check=req.perform_regression_check
        )
        return recommendation
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
