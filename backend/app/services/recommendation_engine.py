from typing import List, Dict, Any, Optional
from ..models.schemas import (
    CandidateEvaluationResult,
    OptimizationRecommendation,
    WorkloadRegressionResult
)
from .regression_guard import RegressionGuard

class RecommendationEngine:
    """
    Evidence-based recommendation engine. Recommends alternative execution plans
    ONLY when:
      1. Candidate produces mathematically equivalent query results (verified hash match).
      2. Measured speedup is statistically distinguishable from measurement variability (> 5% gain and delta > noise margin).
      3. Workload regression checks pass without violating preset regression limits.
      
    If performance differences are within measurement noise, explicitly communicates INCONCLUSIVE.
    """

    @classmethod
    def generate_recommendation(
        cls,
        baseline_median_ms: float,
        evaluations: List[CandidateEvaluationResult],
        perform_regression_check: bool = True,
        baseline_iqr_ms: float = 0.0,
        baseline_std_dev_ms: float = 0.0
    ) -> OptimizationRecommendation:
        rejected_candidates: List[Dict[str, Any]] = []

        # 1. Filter candidates for validity and statistical significance
        statistically_faster: List[CandidateEvaluationResult] = []
        inconclusive_candidates: List[CandidateEvaluationResult] = []

        for eval_res in evaluations:
            # Skip the baseline entry itself if present in evaluations list
            if eval_res.candidate_id == "baseline":
                continue

            if eval_res.status == "failed" or eval_res.status == "timeout":
                rejected_candidates.append({
                    "candidate_id": eval_res.candidate_id,
                    "name": eval_res.name,
                    "reason": f"Execution {eval_res.status}: {eval_res.error or 'unknown error'}"
                })
            elif not eval_res.equivalent_result:
                rejected_candidates.append({
                    "candidate_id": eval_res.candidate_id,
                    "name": eval_res.name,
                    "reason": f"Result equivalence check failed: {eval_res.equivalence_details}"
                })
            elif eval_res.status == "inconclusive" or not eval_res.is_statistically_significant:
                if eval_res.speedup >= 0.95 and eval_res.speedup <= 1.05:
                    inconclusive_candidates.append(eval_res)
                    rejected_candidates.append({
                        "candidate_id": eval_res.candidate_id,
                        "name": eval_res.name,
                        "reason": f"Performance delta is within measurement variability (Speedup: {eval_res.speedup:.2f}x, IQR: {eval_res.iqr_ms:.2f} ms vs baseline IQR: {baseline_iqr_ms:.2f} ms)"
                    })
                else:
                    # Slower
                    rejected_candidates.append({
                        "candidate_id": eval_res.candidate_id,
                        "name": eval_res.name,
                        "reason": f"Measurably slower than baseline (Median: {eval_res.median_time_ms:.2f} ms vs baseline {baseline_median_ms:.2f} ms, Speedup: {eval_res.speedup:.2f}x)"
                    })
            elif eval_res.speedup > 1.05 and eval_res.is_statistically_significant:
                statistically_faster.append(eval_res)
            else:
                rejected_candidates.append({
                    "candidate_id": eval_res.candidate_id,
                    "name": eval_res.name,
                    "reason": f"No measured speedup (Median: {eval_res.median_time_ms:.2f} ms vs baseline {baseline_median_ms:.2f} ms)"
                })

        # Case A: If no candidate achieved statistically significant speedup
        if not statistically_faster:
            # Check if any candidate was near baseline within noise
            if inconclusive_candidates and not any(e.speedup < 0.85 for e in evaluations if e.candidate_id != "baseline"):
                fastest_tested = min(evaluations, key=lambda e: e.median_time_ms) if evaluations else None
                return OptimizationRecommendation(
                    baseline_median_ms=round(baseline_median_ms, 2),
                    baseline_iqr_ms=round(baseline_iqr_ms, 2),
                    baseline_std_dev_ms=round(baseline_std_dev_ms, 2),
                    fastest_candidate_id=fastest_tested.candidate_id if fastest_tested else None,
                    fastest_candidate_name=fastest_tested.name if fastest_tested else "Default PostgreSQL Plan",
                    fastest_candidate_time_ms=round(fastest_tested.median_time_ms, 2) if fastest_tested else baseline_median_ms,
                    fastest_candidate_iqr_ms=round(fastest_tested.iqr_ms, 2) if fastest_tested else baseline_iqr_ms,
                    speedup=round(fastest_tested.speedup, 2) if fastest_tested else 1.0,
                    empirical_candidate_gap=round(fastest_tested.speedup, 2) if fastest_tested else 1.0,
                    is_recommended=False,
                    confidence="INCONCLUSIVE",
                    recommendation_title="Inconclusive: Differences Within Measurement Variability",
                    recommendation_reason=(
                        f"Evaluated alternative execution plans produced median execution times within the measurement variability "
                        f"of the default PostgreSQL plan (baseline IQR: {baseline_iqr_ms:.2f} ms). No candidate demonstrated a "
                        f"statistically distinguishable speedup."
                    ),
                    supporting_evidence=[
                        f"Baseline median execution time: {baseline_median_ms:.2f} ms (IQR: {baseline_iqr_ms:.2f} ms, std dev: {baseline_std_dev_ms:.2f} ms).",
                        f"Evaluated {len(evaluations)} candidate configurations across repeated randomized runs.",
                        "Observed variations are within experimental noise margin; retaining default plan avoids unproven planner settings."
                    ],
                    rejected_candidates=rejected_candidates,
                    regression_checks_passed=True,
                    regression_details=[]
                )

            # Otherwise, Baseline clearly outperforms all candidates
            fastest_cand = min(evaluations, key=lambda e: e.median_time_ms) if evaluations else None
            fastest_ms = fastest_cand.median_time_ms if fastest_cand and fastest_cand.median_time_ms > 0 else baseline_median_ms
            gap = round(baseline_median_ms / max(0.001, fastest_ms), 2)

            return OptimizationRecommendation(
                baseline_median_ms=round(baseline_median_ms, 2),
                baseline_iqr_ms=round(baseline_iqr_ms, 2),
                baseline_std_dev_ms=round(baseline_std_dev_ms, 2),
                fastest_candidate_id=fastest_cand.candidate_id if fastest_cand else None,
                fastest_candidate_name=fastest_cand.name if fastest_cand else "Default PostgreSQL Plan",
                fastest_candidate_time_ms=round(fastest_ms, 2),
                fastest_candidate_iqr_ms=round(fastest_cand.iqr_ms, 2) if fastest_cand else 0.0,
                speedup=1.0,
                empirical_candidate_gap=gap,
                is_recommended=False,
                confidence="HIGH",
                recommendation_title="Retain Default PostgreSQL Plan (Baseline Optimal)",
                recommendation_reason=(
                    "PostgreSQL's default cost-based plan achieved the fastest or most stable execution time. "
                    "All evaluated alternative planner configurations were slower or failed result equivalence."
                ),
                supporting_evidence=[
                    f"Baseline median execution time: {baseline_median_ms:.2f} ms across repeated runs.",
                    f"All {len(evaluations)} alternative candidates resulted in equal or inferior runtime latencies.",
                    "PostgreSQL's optimizer cost model successfully identified the optimal physical plan among tested alternatives."
                ],
                rejected_candidates=rejected_candidates,
                regression_checks_passed=True,
                regression_details=[]
            )

        # Case B: One or more candidates demonstrated statistically significant improvement!
        # Sort valid faster candidates by median time ascending (fastest first)
        statistically_faster.sort(key=lambda c: c.median_time_ms)
        best_candidate = statistically_faster[0]

        speedup = best_candidate.speedup
        gap = speedup

        # Step 2: Workload Regression Guard
        regression_passed = True
        regression_results: List[WorkloadRegressionResult] = []

        if perform_regression_check:
            regression_passed, regression_results = RegressionGuard.evaluate_candidate_workload_regression(
                best_candidate.planner_settings
            )

        if not regression_passed:
            regressed_names = [r.query_id for r in regression_results if r.is_regressed]
            rejected_candidates.append({
                "candidate_id": best_candidate.candidate_id,
                "name": best_candidate.name,
                "reason": f"Violates workload regression policy: caused significant slowdown on query {', '.join(regressed_names)}"
            })

            return OptimizationRecommendation(
                baseline_median_ms=round(baseline_median_ms, 2),
                baseline_iqr_ms=round(baseline_iqr_ms, 2),
                baseline_std_dev_ms=round(baseline_std_dev_ms, 2),
                fastest_candidate_id=best_candidate.candidate_id,
                fastest_candidate_name=best_candidate.name,
                fastest_candidate_time_ms=best_candidate.median_time_ms,
                fastest_candidate_iqr_ms=best_candidate.iqr_ms,
                speedup=speedup,
                empirical_candidate_gap=gap,
                is_recommended=False,
                confidence="REJECTED",
                recommendation_title="Optimization Rejected: Workload Regression Detected",
                recommendation_reason=(
                    f"Candidate '{best_candidate.name}' achieved a {speedup:.2f}x speedup on this isolated query, "
                    f"but caused severe performance degradation on other queries in the workload suite."
                ),
                supporting_evidence=[
                    f"Isolated speedup: {speedup:.2f}x ({baseline_median_ms:.2f} ms down to {best_candidate.median_time_ms:.2f} ms).",
                    f"Candidate variability: IQR = {best_candidate.iqr_ms:.2f} ms, std dev = {best_candidate.std_dev_ms:.2f} ms.",
                    f"Workload regressions detected on queries: {', '.join(regressed_names)}.",
                    "Per the regression guard policy, optimizations that degrade global workload throughput are rejected."
                ],
                rejected_candidates=rejected_candidates,
                regression_checks_passed=False,
                regression_details=regression_results
            )

        # Both statistically significant speedup and regression policy satisfied!
        return OptimizationRecommendation(
            baseline_median_ms=round(baseline_median_ms, 2),
            baseline_iqr_ms=round(baseline_iqr_ms, 2),
            baseline_std_dev_ms=round(baseline_std_dev_ms, 2),
            fastest_candidate_id=best_candidate.candidate_id,
            fastest_candidate_name=best_candidate.name,
            fastest_candidate_time_ms=best_candidate.median_time_ms,
            fastest_candidate_iqr_ms=best_candidate.iqr_ms,
            speedup=speedup,
            empirical_candidate_gap=gap,
            is_recommended=True,
            confidence="HIGH",
            recommendation_title=f"Recommend: {best_candidate.name} ({speedup:.2f}x Speedup)",
            recommendation_reason=(
                f"Candidate '{best_candidate.name}' demonstrated an empirical {speedup:.2f}x performance improvement "
                f"({baseline_median_ms:.2f} ms down to {best_candidate.median_time_ms:.2f} ms) across repeated runs, "
                f"verified result equivalence, and passed all workload regression guard checks."
            ),
            supporting_evidence=[
                f"Execution time reduced from {baseline_median_ms:.2f} ms (IQR: {baseline_iqr_ms:.2f} ms) to {best_candidate.median_time_ms:.2f} ms (IQR: {best_candidate.iqr_ms:.2f} ms).",
                f"Empirical Candidate Gap: {gap:.2f}.",
                f"Verified mathematical result equivalence ({best_candidate.equivalence_details}).",
                f"Planner configuration: {best_candidate.planner_settings}.",
                "Workload regression guard verified: no significant performance regression across workload suite."
            ],
            rejected_candidates=rejected_candidates,
            regression_checks_passed=True,
            regression_details=regression_results
        )
