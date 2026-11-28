import statistics
import random
import time
from typing import List, Dict, Any, Optional, Tuple
from ..database.connection import get_db_connection
from .query_validator import validate_read_only_query
from .equivalence_checker import EquivalenceChecker
from ..models.schemas import CandidatePlan, CandidateEvaluationResult
from ..config import settings

class BenchmarkEngine:
    """
    Controlled benchmarking of execution plan candidates and baseline.
    Applies randomized interleaved execution order across repeated runs (default: 5 warmup, 20 measured),
    keeps planning time distinct from execution time, computes IQR and statistical variance,
    and performs result tuple equivalence verification.
    """

    @classmethod
    def benchmark_workload_session(
        cls,
        sql: str,
        candidates: List[CandidatePlan],
        warmup_runs: int = 5,
        measured_runs: int = 20,
        timeout_ms: Optional[int] = None
    ) -> Tuple[CandidateEvaluationResult, List[CandidateEvaluationResult]]:
        """
        Benchmarks the Baseline Plan and all valid Candidate Plans under identical conditions.
        Returns: (baseline_evaluation, candidate_evaluations)
        """
        validate_read_only_query(sql)
        effective_timeout = timeout_ms or settings.QUERY_TIMEOUT_MS

        # 1. Prepare target list: Baseline (candidate_id='baseline') + Valid Distinct Candidates
        targets = [{
            "id": "baseline",
            "name": "Default PostgreSQL Plan",
            "settings": None,
            "is_baseline": True,
            "cand_ref": None
        }]

        valid_candidates: List[CandidatePlan] = []
        for c in candidates:
            if not c.identical_to_baseline and c.generation_status == "success":
                valid_candidates.append(c)
                targets.append({
                    "id": c.candidate_id,
                    "name": c.name,
                    "settings": c.planner_settings,
                    "is_baseline": False,
                    "cand_ref": c
                })

        # 2. Warmup Phase (5 runs default)
        for _ in range(max(1, warmup_runs)):
            for t in targets:
                try:
                    with get_db_connection(timeout_ms=effective_timeout, read_only=True, planner_settings=t["settings"]) as conn:
                        with conn.cursor() as cur:
                            cur.execute(f"EXPLAIN (ANALYZE, FORMAT JSON) {sql}")
                            cur.fetchall()
                except Exception:
                    pass

        # 3. Measured Phase (20 runs default) with Randomized Interleaved Ordering
        measurements: Dict[str, Dict[str, List[float]]] = {
            t["id"]: {"exec": [], "plan": []} for t in targets
        }
        target_errors: Dict[str, str] = {}

        for _ in range(max(1, measured_runs)):
            # Randomize order of execution in each round to eliminate order bias & thermal/caching bias
            shuffled_targets = list(targets)
            random.shuffle(shuffled_targets)

            for t in shuffled_targets:
                tid = t["id"]
                if tid in target_errors:
                    continue
                try:
                    with get_db_connection(timeout_ms=effective_timeout, read_only=True, planner_settings=t["settings"]) as conn:
                        with conn.cursor() as cur:
                            cur.execute(f"EXPLAIN (ANALYZE, FORMAT JSON) {sql}")
                            row = cur.fetchone()
                            if row and row[0]:
                                plan_data = row[0][0]
                                e_time = float(plan_data.get("Execution Time", 0.0))
                                p_time = float(plan_data.get("Planning Time", 0.0))
                                measurements[tid]["exec"].append(e_time)
                                measurements[tid]["plan"].append(p_time)
                except Exception as ex:
                    target_errors[tid] = str(ex)

        # 4. Fetch Baseline Sample Result Tuples for Equivalence Checks
        baseline_rows = []
        try:
            with get_db_connection(timeout_ms=effective_timeout, read_only=True) as conn:
                with conn.cursor() as cur:
                    cur.execute(sql)
                    raw_tuples = cur.fetchmany(settings.MAX_RESULT_ROWS)
                    for r in raw_tuples:
                        baseline_rows.append(list(r))
        except Exception as ex:
            baseline_rows = []

        # 5. Calculate Statistics for Baseline
        base_execs = measurements["baseline"]["exec"]
        base_plans = measurements["baseline"]["plan"]
        if not base_execs:
            raise RuntimeError(f"Baseline benchmark failed: {target_errors.get('baseline', 'No timing data recorded')}")

        base_stats = cls._calculate_stats(base_execs, base_plans)

        baseline_eval = CandidateEvaluationResult(
            candidate_id="baseline",
            name="Default PostgreSQL Plan",
            planner_settings={},
            execution_times_ms=[round(x, 3) for x in base_execs],
            planning_times_ms=[round(x, 3) for x in base_plans],
            median_time_ms=base_stats["median"],
            mean_time_ms=base_stats["mean"],
            min_time_ms=base_stats["min"],
            max_time_ms=base_stats["max"],
            std_dev_ms=base_stats["std_dev"],
            iqr_ms=base_stats["iqr"],
            q25_ms=base_stats["q25"],
            q75_ms=base_stats["q75"],
            median_planning_time_ms=base_stats["median_plan"],
            speedup=1.0,
            is_statistically_significant=True,
            significance_note="Baseline measurement reference",
            equivalent_result=True,
            equivalence_details="Baseline ground-truth result tuples",
            status="success",
            error=None
        )

        # 6. Calculate Statistics & Equivalence for Candidates
        candidate_evaluations: List[CandidateEvaluationResult] = []

        for cand in valid_candidates:
            cid = cand.candidate_id
            if cid in target_errors or not measurements[cid]["exec"]:
                err = target_errors.get(cid, "Execution failed or timed out during benchmarking.")
                candidate_evaluations.append(CandidateEvaluationResult(
                    candidate_id=cid,
                    name=cand.name,
                    planner_settings=cand.planner_settings,
                    execution_times_ms=[],
                    planning_times_ms=[],
                    median_time_ms=0.0,
                    mean_time_ms=0.0,
                    min_time_ms=0.0,
                    max_time_ms=0.0,
                    std_dev_ms=0.0,
                    iqr_ms=0.0,
                    q25_ms=0.0,
                    q75_ms=0.0,
                    median_planning_time_ms=0.0,
                    speedup=0.0,
                    is_statistically_significant=False,
                    significance_note=err,
                    equivalent_result=False,
                    equivalence_details="Execution error before equivalence check",
                    status="failed",
                    error=err
                ))
                continue

            c_execs = measurements[cid]["exec"]
            c_plans = measurements[cid]["plan"]
            c_stats = cls._calculate_stats(c_execs, c_plans)

            # Result equivalence check
            c_rows = []
            try:
                with get_db_connection(timeout_ms=effective_timeout, read_only=True, planner_settings=cand.planner_settings) as conn:
                    with conn.cursor() as cur:
                        cur.execute(sql)
                        raw_tuples = cur.fetchmany(settings.MAX_RESULT_ROWS)
                        for r in raw_tuples:
                            c_rows.append(list(r))
                is_equivalent, eq_details = EquivalenceChecker.verify_equivalence(baseline_rows, c_rows)
            except Exception as e:
                is_equivalent, eq_details = False, f"Equivalence check query failed: {str(e)}"

            # Calculate speedup = baseline_median / candidate_median
            speedup = round(base_stats["median"] / max(0.001, c_stats["median"]), 3)

            # Statistical significance analysis against measurement variability
            delta = base_stats["median"] - c_stats["median"]
            noise_threshold = max(0.015, (base_stats["iqr"] + c_stats["iqr"]) * 0.5)

            if not is_equivalent:
                sig_note = "Result mismatch: candidate results differ from baseline."
                status = "mismatch"
                is_sig = False
            elif speedup > 1.05 and delta > noise_threshold:
                sig_note = f"Statistically significant improvement (+{delta:.2f} ms faster than baseline, exceeding combined IQR noise margin of {noise_threshold:.2f} ms)."
                status = "success"
                is_sig = True
            elif abs(delta) <= noise_threshold or (0.95 <= speedup <= 1.05):
                sig_note = f"Inconclusive: performance delta of {delta:.3f} ms is within measurement variability (baseline IQR: {base_stats['iqr']:.2f} ms, candidate IQR: {c_stats['iqr']:.2f} ms)."
                status = "inconclusive"
                is_sig = False
            else:
                sig_note = f"Candidate is slower than baseline by {-delta:.2f} ms (Speedup: {speedup:.2f}x)."
                status = "success" # Executed properly, but slower
                is_sig = False

            candidate_evaluations.append(CandidateEvaluationResult(
                candidate_id=cid,
                name=cand.name,
                planner_settings=cand.planner_settings,
                execution_times_ms=[round(x, 3) for x in c_execs],
                planning_times_ms=[round(x, 3) for x in c_plans],
                median_time_ms=c_stats["median"],
                mean_time_ms=c_stats["mean"],
                min_time_ms=c_stats["min"],
                max_time_ms=c_stats["max"],
                std_dev_ms=c_stats["std_dev"],
                iqr_ms=c_stats["iqr"],
                q25_ms=c_stats["q25"],
                q75_ms=c_stats["q75"],
                median_planning_time_ms=c_stats["median_plan"],
                speedup=speedup,
                is_statistically_significant=is_sig,
                significance_note=sig_note,
                equivalent_result=is_equivalent,
                equivalence_details=eq_details,
                status=status,
                error=None
            ))

        return baseline_eval, candidate_evaluations

    @staticmethod
    def _calculate_stats(exec_times: List[float], plan_times: List[float]) -> Dict[str, float]:
        if not exec_times:
            return {"median": 0.0, "mean": 0.0, "min": 0.0, "max": 0.0, "std_dev": 0.0, "iqr": 0.0, "q25": 0.0, "q75": 0.0, "median_plan": 0.0}

        med_exec = statistics.median(exec_times)
        mean_exec = statistics.mean(exec_times)
        min_exec = min(exec_times)
        max_exec = max(exec_times)
        std_exec = statistics.stdev(exec_times) if len(exec_times) > 1 else 0.0

        if len(exec_times) >= 4:
            quants = statistics.quantiles(exec_times, n=4)
            q25 = quants[0]
            q75 = quants[2]
            iqr = q75 - q25
        else:
            q25 = min_exec
            q75 = max_exec
            iqr = max_exec - min_exec

        med_plan = statistics.median(plan_times) if plan_times else 0.0

        return {
            "median": round(med_exec, 3),
            "mean": round(mean_exec, 3),
            "min": round(min_exec, 3),
            "max": round(max_exec, 3),
            "std_dev": round(std_exec, 3),
            "iqr": round(iqr, 3),
            "q25": round(q25, 3),
            "q75": round(q75, 3),
            "median_plan": round(med_plan, 3)
        }
