from typing import List, Dict, Any, Optional
from ..database.connection import get_db_connection
from .query_validator import validate_read_only_query
from .explain_parser import ExplainParser
from ..models.schemas import CandidatePlan, ParsedPlanNode

CANDIDATE_STRATEGIES = [
    {
        "id": "cand_hash_join",
        "name": "Force Hash Join Strategy",
        "description": "Disables Nested Loops and Merge Joins, compelling PostgreSQL to use Hash Joins for table combinations.",
        "settings": {"enable_nestloop": "off", "enable_mergejoin": "off"}
    },
    {
        "id": "cand_nestloop",
        "name": "Force Nested Loop Strategy",
        "description": "Disables Hash Joins and Merge Joins, steering the planner toward index-backed Nested Loop Joins.",
        "settings": {"enable_hashjoin": "off", "enable_mergejoin": "off"}
    },
    {
        "id": "cand_merge_join",
        "name": "Force Merge Join Strategy",
        "description": "Disables Hash and Nested Loop Joins, testing whether pre-sorted Merge Joins perform better.",
        "settings": {"enable_hashjoin": "off", "enable_nestloop": "off"}
    },
    {
        "id": "cand_prefer_index",
        "name": "Prefer Index Access Paths",
        "description": "Disables Sequential Scans to test if Index Scans or Bitmap Scans yield lower execution latency.",
        "settings": {"enable_seqscan": "off"}
    },
    {
        "id": "cand_prefer_seq",
        "name": "Prefer Sequential Access Paths",
        "description": "Disables Index and Bitmap Scans to evaluate sequential memory/cache throughput against random index I/O.",
        "settings": {"enable_indexscan": "off", "enable_indexonlyscan": "off", "enable_bitmapscan": "off"}
    },
    {
        "id": "cand_strict_join_order",
        "name": "Fixed Join Order (No Join Collapse)",
        "description": "Restricts join_collapse_limit and from_collapse_limit to 1, forcing exact lexical join order.",
        "settings": {"join_collapse_limit": "1", "from_collapse_limit": "1"}
    },
    {
        "id": "cand_sort_aggregate",
        "name": "Sort-Based Group Aggregate",
        "description": "Disables HashAggregate (enable_hashagg = off), forcing Sort + GroupAggregate pipelines.",
        "settings": {"enable_hashagg": "off"}
    },
    {
        "id": "cand_disable_memoize",
        "name": "Disable Memoize Cache",
        "description": "Disables Memoize nodes (enable_memoize = off) on inner side of Nested Loops to measure raw join latency.",
        "settings": {"enable_memoize": "off"}
    },
    {
        "id": "cand_high_work_mem",
        "name": "Expanded Work Memory (64MB)",
        "description": "Sets work_mem = 64MB to evaluate whether single-batch in-memory hashing or in-memory quicksort improves latency.",
        "settings": {"work_mem": "64MB"}
    }
]

class CandidateGenerator:
    """
    Generates and verifies alternative execution plan candidates using transaction-local planner settings.
    Discards duplicates, accurately detects identical plans, and extracts concrete plan differences.
    """

    @classmethod
    def generate_candidates(
        cls,
        sql: str,
        baseline_plan: ParsedPlanNode,
        timeout_ms: Optional[int] = None
    ) -> List[CandidatePlan]:
        validate_read_only_query(sql)

        baseline_sig = ExplainParser.get_plan_signature(baseline_plan)
        candidates: List[CandidatePlan] = []
        observed_signatures: Dict[str, str] = {baseline_sig: "Baseline"}

        for strategy in CANDIDATE_STRATEGIES:
            cid = strategy["id"]
            name = strategy["name"]
            desc = strategy["description"]
            settings = strategy["settings"]

            try:
                with get_db_connection(timeout_ms=timeout_ms, read_only=True, planner_settings=settings) as conn:
                    with conn.cursor() as cur:
                        cur.execute(f"EXPLAIN (FORMAT JSON) {sql}")
                        row = cur.fetchone()
                        if not row:
                            continue
                        explain_json = row[0]

                parsed_plan, planning_time, _ = ExplainParser.parse(explain_json)
                plan_sig = ExplainParser.get_plan_signature(parsed_plan)

                is_identical_to_baseline = (plan_sig == baseline_sig)
                is_duplicate = (plan_sig in observed_signatures and not is_identical_to_baseline)
                dup_of = observed_signatures.get(plan_sig) if is_duplicate else None

                status = "success"
                if is_identical_to_baseline:
                    status = "identical"
                    diff_changes = ["Identical Plan (PostgreSQL selected default plan despite planner hint)"]
                elif is_duplicate:
                    status = "identical"
                    diff_changes = [f"Duplicate Plan (Identical operator tree to {dup_of})"]
                else:
                    observed_signatures[plan_sig] = name
                    diff_changes = ExplainParser.diff_plans(baseline_plan, parsed_plan)

                candidates.append(CandidatePlan(
                    candidate_id=cid,
                    name=name,
                    description=desc,
                    planner_settings=settings,
                    plan_tree=parsed_plan,
                    raw_json=explain_json,
                    estimated_cost=round(parsed_plan.total_cost, 2),
                    planning_time_ms=round(planning_time, 3),
                    identical_to_baseline=is_identical_to_baseline,
                    identical_to_candidate_id=dup_of,
                    generation_status=status,
                    plan_signature=plan_sig,
                    structural_changes=diff_changes
                ))
            except Exception as e:
                candidates.append(CandidatePlan(
                    candidate_id=cid,
                    name=name,
                    description=desc,
                    planner_settings=settings,
                    plan_tree=None,
                    raw_json=None,
                    estimated_cost=0.0,
                    planning_time_ms=0.0,
                    identical_to_baseline=False,
                    identical_to_candidate_id=None,
                    generation_status="failed",
                    plan_signature="",
                    structural_changes=[f"Generation failed: {str(e)}"]
                ))

        return candidates
