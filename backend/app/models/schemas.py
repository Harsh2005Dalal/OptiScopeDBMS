from __future__ import annotations
from typing import List, Dict, Any, Optional, Literal
from pydantic import BaseModel, Field

class QueryRequest(BaseModel):
    query: str = Field(..., description="The SQL query to analyze")
    timeout_ms: Optional[int] = Field(None, description="Optional statement timeout in milliseconds")
    analyze: bool = Field(True, description="Whether to execute EXPLAIN ANALYZE or only EXPLAIN")
    buffers: bool = Field(True, description="Whether to capture buffer usage statistics")

class ParsedPlanNode(BaseModel):
    node_id: str
    node_type: str
    relation_name: Optional[str] = None
    schema_name: Optional[str] = None
    alias: Optional[str] = None
    index_name: Optional[str] = None
    startup_cost: float = 0.0
    total_cost: float = 0.0
    plan_rows: float = 0.0
    plan_width: int = 0
    actual_startup_time: Optional[float] = None
    actual_total_time: Optional[float] = None
    actual_rows: Optional[float] = None
    actual_loops: Optional[int] = None
    total_actual_rows: Optional[float] = None
    total_estimated_rows: Optional[float] = None
    exclusive_time: Optional[float] = None
    inclusive_time: Optional[float] = None
    exclusive_pct: Optional[float] = None
    is_expensive: bool = False
    expensive_reason: Optional[str] = None
    q_error: Optional[float] = None
    q_error_status: Literal["VALID", "EARLY_TERMINATED", "NOT_COMPARABLE"] = "VALID"
    q_error_exclusion_reason: Optional[str] = None
    cardinality_nature: Optional[Literal["exact", "underestimated", "overestimated", "zero_actual", "zero_estimated"]] = None
    filter_condition: Optional[str] = None
    index_cond: Optional[str] = None
    hash_cond: Optional[str] = None
    rows_removed_by_filter: Optional[int] = None
    rows_removed_by_index_recheck: Optional[int] = None
    join_type: Optional[str] = None
    sort_key: Optional[List[str]] = None
    sort_method: Optional[str] = None
    sort_space_used: Optional[int] = None
    sort_space_type: Optional[str] = None
    shared_hit_blocks: Optional[int] = None
    shared_read_blocks: Optional[int] = None
    shared_dirtied_blocks: Optional[int] = None
    shared_written_blocks: Optional[int] = None
    error_origin: Literal["independent", "propagated", "none"] = "none"
    propagated_from_node_id: Optional[str] = None
    propagated_from_node_type: Optional[str] = None
    parent_relationship: Optional[str] = None
    subplan_name: Optional[str] = None
    parallel_aware: bool = False
    workers_planned: Optional[int] = None
    workers_launched: Optional[int] = None
    hash_batches: Optional[int] = None
    hash_buckets: Optional[int] = None
    peak_memory_usage: Optional[int] = None
    children: List[ParsedPlanNode] = Field(default_factory=list)

class QErrorSummary(BaseModel):
    max_q_error: float = 1.0
    mean_q_error: float = 1.0
    geometric_mean_q_error: float = 1.0
    total_nodes_evaluated: int = 0
    valid_nodes_count: int = 0
    early_terminated_nodes_count: int = 0
    not_comparable_nodes_count: int = 0
    problematic_nodes_count: int = 0
    worst_node: Optional[Dict[str, Any]] = None
    zero_row_cases: int = 0

class DiagnosticAlert(BaseModel):
    id: str
    title: str
    severity: Literal["INFO", "WARNING", "CRITICAL"]
    category: str
    node_id: Optional[str] = None
    node_type: Optional[str] = None
    description: str
    evidence: str
    performance_impact: str
    suggested_action: str
    academic_caveat: str
    is_performance_concern: bool = True
    originating_node_id: Optional[str] = None

class BaselinePlanResponse(BaseModel):
    query: str
    plan_tree: ParsedPlanNode
    raw_json: Any
    planning_time_ms: float
    execution_time_ms: float
    total_cost: float
    q_error_summary: QErrorSummary
    diagnostics: List[DiagnosticAlert]
    row_count: Optional[int] = None
    column_names: Optional[List[str]] = None
    sample_rows: Optional[List[List[Any]]] = None

class CandidatePlan(BaseModel):
    candidate_id: str
    name: str
    description: str
    planner_settings: Dict[str, str]
    plan_tree: Optional[ParsedPlanNode] = None
    raw_json: Optional[Any] = None
    estimated_cost: float = 0.0
    planning_time_ms: float = 0.0
    identical_to_baseline: bool = False
    identical_to_candidate_id: Optional[str] = None
    generation_status: Literal["success", "identical", "failed"] = "success"
    plan_signature: str = ""
    structural_changes: List[str] = Field(default_factory=list)

class CandidateEvaluationResult(BaseModel):
    candidate_id: str
    name: str
    planner_settings: Dict[str, str]
    execution_times_ms: List[float]
    planning_times_ms: List[float] = Field(default_factory=list)
    median_time_ms: float
    mean_time_ms: float = 0.0
    min_time_ms: float = 0.0
    max_time_ms: float = 0.0
    std_dev_ms: float = 0.0
    iqr_ms: float = 0.0
    q25_ms: float = 0.0
    q75_ms: float = 0.0
    median_planning_time_ms: float = 0.0
    speedup: float
    is_statistically_significant: bool = True
    significance_note: str = ""
    equivalent_result: bool
    equivalence_details: str
    status: Literal["success", "failed", "timeout", "mismatch", "inconclusive"] = "success"
    error: Optional[str] = None

class WorkloadRegressionResult(BaseModel):
    query_id: str
    query_name: str
    baseline_time_ms: float
    candidate_time_ms: float
    speedup: float
    regression_percent: float
    is_regressed: bool

class OptimizationRecommendation(BaseModel):
    baseline_median_ms: float
    baseline_iqr_ms: float = 0.0
    baseline_std_dev_ms: float = 0.0
    fastest_candidate_id: Optional[str] = None
    fastest_candidate_name: Optional[str] = None
    fastest_candidate_time_ms: Optional[float] = None
    fastest_candidate_iqr_ms: Optional[float] = None
    speedup: float = 1.0
    empirical_candidate_gap: float = 1.0
    is_recommended: bool = False
    confidence: Literal["HIGH", "MODERATE", "INCONCLUSIVE", "REJECTED"] = "MODERATE"
    recommendation_title: str
    recommendation_reason: str
    supporting_evidence: List[str]
    rejected_candidates: List[Dict[str, Any]]
    regression_checks_passed: bool
    regression_details: List[WorkloadRegressionResult] = Field(default_factory=list)

class WorkloadQuery(BaseModel):
    id: str
    name: str
    category: str
    description: str
    sql: str
    tags: List[str] = Field(default_factory=list)

class WorkloadBenchmarkRunResult(BaseModel):
    benchmark_id: str
    timestamp: str
    total_queries: int
    completed_queries: int
    queries: List[Dict[str, Any]]
    total_baseline_ms: float
    total_optimized_ms: float
    overall_speedup: float
