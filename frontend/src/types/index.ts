export interface ParsedPlanNode {
  node_id: string;
  node_type: string;
  relation_name?: string | null;
  schema_name?: string | null;
  alias?: string | null;
  index_name?: string | null;
  startup_cost: number;
  total_cost: number;
  plan_rows: number;
  plan_width: number;
  actual_startup_time?: number | null;
  actual_total_time?: number | null;
  actual_rows?: number | null;
  actual_loops?: number | null;
  total_actual_rows?: number | null;
  total_estimated_rows?: number | null;
  exclusive_time?: number | null;
  inclusive_time?: number | null;
  exclusive_pct?: number | null;
  is_expensive?: boolean;
  expensive_reason?: string | null;
  q_error?: number | null;
  q_error_status: "VALID" | "EARLY_TERMINATED" | "NOT_COMPARABLE";
  q_error_exclusion_reason?: string | null;
  cardinality_nature?: "exact" | "underestimated" | "overestimated" | "zero_actual" | "zero_estimated" | null;
  filter_condition?: string | null;
  index_cond?: string | null;
  hash_cond?: string | null;
  rows_removed_by_filter?: number | null;
  rows_removed_by_index_recheck?: number | null;
  join_type?: string | null;
  sort_key?: string[] | null;
  sort_method?: string | null;
  sort_space_used?: number | null;
  sort_space_type?: string | null;
  shared_hit_blocks?: number | null;
  shared_read_blocks?: number | null;
  shared_dirtied_blocks?: number | null;
  shared_written_blocks?: number | null;
  error_origin?: "independent" | "propagated" | "none";
  propagated_from_node_id?: string | null;
  propagated_from_node_type?: string | null;
  parent_relationship?: string | null;
  subplan_name?: string | null;
  parallel_aware?: boolean;
  workers_planned?: number | null;
  workers_launched?: number | null;
  hash_batches?: number | null;
  hash_buckets?: number | null;
  peak_memory_usage?: number | null;
  children: ParsedPlanNode[];
}

export interface QErrorSummary {
  max_q_error: number;
  mean_q_error: number;
  geometric_mean_q_error: number;
  total_nodes_evaluated: number;
  valid_nodes_count: number;
  early_terminated_nodes_count: number;
  not_comparable_nodes_count: number;
  problematic_nodes_count: number;
  worst_node?: {
    node_id: string;
    node_type: string;
    relation_name?: string;
    estimated_rows: number;
    actual_rows: number;
    q_error: number;
    cardinality_nature: string;
    classification: string;
    error_origin?: string;
    propagated_from?: string;
  } | null;
  zero_row_cases: number;
}

export interface DiagnosticAlert {
  id: string;
  title: string;
  severity: "INFO" | "WARNING" | "CRITICAL";
  category: string;
  node_id?: string | null;
  node_type?: string | null;
  description: string;
  evidence: string;
  performance_impact: string;
  suggested_action: string;
  academic_caveat: string;
  is_performance_concern?: boolean;
  originating_node_id?: string | null;
}

export interface BaselinePlanResponse {
  query: string;
  plan_tree: ParsedPlanNode;
  raw_json: any;
  planning_time_ms: number;
  execution_time_ms: number;
  total_cost: number;
  q_error_summary: QErrorSummary;
  diagnostics: DiagnosticAlert[];
  row_count?: number | null;
  column_names?: string[] | null;
  sample_rows?: any[][] | null;
}

export interface CandidatePlan {
  candidate_id: string;
  name: string;
  description: string;
  planner_settings: Record<string, string>;
  plan_tree?: ParsedPlanNode | null;
  raw_json?: any | null;
  estimated_cost: number;
  planning_time_ms: number;
  identical_to_baseline: boolean;
  identical_to_candidate_id?: string | null;
  generation_status: "success" | "identical" | "failed";
  plan_signature: string;
  structural_changes: string[];
}

export interface CandidateEvaluationResult {
  candidate_id: string;
  name: string;
  planner_settings: Record<string, string>;
  execution_times_ms: number[];
  planning_times_ms: number[];
  median_time_ms: number;
  mean_time_ms: number;
  min_time_ms: number;
  max_time_ms: number;
  std_dev_ms: number;
  iqr_ms: number;
  q25_ms: number;
  q75_ms: number;
  median_planning_time_ms: number;
  speedup: number;
  is_statistically_significant: boolean;
  significance_note: string;
  equivalent_result: boolean;
  equivalence_details: string;
  status: "success" | "failed" | "timeout" | "mismatch" | "inconclusive";
  error?: string | null;
}

export interface WorkloadRegressionResult {
  query_id: string;
  query_name: string;
  baseline_time_ms: number;
  candidate_time_ms: number;
  speedup: number;
  regression_percent: number;
  is_regressed: boolean;
}

export interface OptimizationRecommendation {
  baseline_median_ms: number;
  baseline_iqr_ms: number;
  baseline_std_dev_ms: number;
  fastest_candidate_id?: string | null;
  fastest_candidate_name?: string | null;
  fastest_candidate_time_ms?: number | null;
  fastest_candidate_iqr_ms?: number | null;
  speedup: number;
  empirical_candidate_gap: number;
  is_recommended: boolean;
  confidence: "HIGH" | "MODERATE" | "INCONCLUSIVE" | "REJECTED";
  recommendation_title: string;
  recommendation_reason: string;
  supporting_evidence: string[];
  rejected_candidates: { candidate_id: string; name: string; reason: string }[];
  regression_checks_passed: boolean;
  regression_details: WorkloadRegressionResult[];
}

export interface WorkloadQuery {
  id: string;
  name: string;
  category: string;
  description: string;
  sql: string;
  tags: string[];
}

export interface WorkloadBenchmarkRunResult {
  benchmark_id: string;
  timestamp: string;
  total_queries: number;
  completed_queries: number;
  queries: {
    query_id: string;
    name: string;
    category: string;
    baseline_time_ms: number;
    optimized_time_ms: number;
    speedup: number;
    max_q_error: number;
    diagnostics_count: number;
    recommended_candidate: string;
    is_improved: boolean;
    error?: string;
  }[];
  total_baseline_ms: number;
  total_optimized_ms: number;
  overall_speedup: number;
}

export interface DatabaseStatus {
  connected: boolean;
  version: string | null;
  database: string;
  user: string;
  port: number;
  host: string;
  error?: string | null;
}

export interface DatabaseTable {
  table_name: string;
  schema_name: string;
  estimated_row_count: number;
  total_bytes: number;
  pretty_size: string;
  index_count: number;
}
