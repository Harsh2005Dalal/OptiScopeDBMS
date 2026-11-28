import {
  BaselinePlanResponse,
  CandidatePlan,
  CandidateEvaluationResult,
  OptimizationRecommendation,
  WorkloadQuery,
  WorkloadBenchmarkRunResult,
  DatabaseStatus,
  DatabaseTable,
} from "../types";

const API_BASE = "";

export async function fetchDatabaseStatus(): Promise<DatabaseStatus> {
  const res = await fetch(`${API_BASE}/api/database/status`);
  if (!res.ok) throw new Error("Failed to fetch database status");
  return res.json();
}

export async function fetchDatabaseTables(): Promise<DatabaseTable[]> {
  const res = await fetch(`${API_BASE}/api/database/tables`);
  if (!res.ok) throw new Error("Failed to fetch database tables");
  return res.json();
}

export async function fetchTableDetails(tableName: string): Promise<any> {
  const res = await fetch(`${API_BASE}/api/database/tables/${encodeURIComponent(tableName)}`);
  if (!res.ok) throw new Error(`Failed to fetch schema for ${tableName}`);
  return res.json();
}

export async function executeQuery(
  sql: string,
  analyze: boolean = true,
  buffers: boolean = true,
  timeoutMs?: number
): Promise<BaselinePlanResponse> {
  const res = await fetch(`${API_BASE}/api/query/execute`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      query: sql,
      analyze,
      buffers,
      timeout_ms: timeoutMs,
    }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Query execution failed");
  }
  return res.json();
}

export async function generateCandidates(
  sql: string,
  timeoutMs?: number
): Promise<CandidatePlan[]> {
  const res = await fetch(`${API_BASE}/api/optimizer/candidates`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      query: sql,
      timeout_ms: timeoutMs,
    }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Candidate generation failed");
  }
  return res.json();
}

export async function evaluateCandidates(
  sql: string,
  candidates: CandidatePlan[],
  warmupRuns: number = 5,
  measuredRuns: number = 20
): Promise<CandidateEvaluationResult[]> {
  const res = await fetch(`${API_BASE}/api/optimizer/evaluate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      query: sql,
      candidates,
      warmup_runs: warmupRuns,
      measured_runs: measuredRuns,
    }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Candidate evaluation failed");
  }
  return res.json();
}

export async function fetchRecommendation(
  baselineMedianMs: number,
  evaluations: CandidateEvaluationResult[],
  checkRegression: boolean = true,
  baselineIqrMs: number = 0.0,
  baselineStdDevMs: number = 0.0
): Promise<OptimizationRecommendation> {
  const res = await fetch(`${API_BASE}/api/optimizer/recommend`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      baseline_median_ms: baselineMedianMs,
      baseline_iqr_ms: baselineIqrMs,
      baseline_std_dev_ms: baselineStdDevMs,
      evaluations,
      perform_regression_check: checkRegression,
    }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Recommendation generation failed");
  }
  return res.json();
}

export async function fetchWorkloadQueries(): Promise<WorkloadQuery[]> {
  const res = await fetch(`${API_BASE}/api/workload/queries`);
  if (!res.ok) throw new Error("Failed to fetch workload queries");
  return res.json();
}

export async function runWorkloadBenchmark(
  queryIds?: string[],
  repetitions: number = 5
): Promise<WorkloadBenchmarkRunResult> {
  const res = await fetch(`${API_BASE}/api/workload/run`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      query_ids: queryIds,
      repetitions,
    }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || "Workload benchmark run failed");
  }
  return res.json();
}
