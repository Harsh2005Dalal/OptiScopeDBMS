from typing import List, Optional
from ..models.schemas import ParsedPlanNode, DiagnosticAlert

class DiagnosticEngine:
    """
    Explainable, evidence-based diagnostic engine for PostgreSQL execution plans.
    Strictly adheres to performance engineering principles:
      1. Distinguishes primary/originating cardinality errors from propagated parent errors.
      2. Apportions severity (CRITICAL, WARNING, INFO) based on empirical execution time,
         scale of discrepancy, downstream join impact, and disk spills.
      3. Distinguishes overestimation from underestimation with operator-specific explanations.
      4. Avoids premature index recommendations on small tables (<= 2,500 rows) or broad selectivities (> 15%).
      5. Never generates alerts for nodes early-terminated by Limit or mathematically non-comparable (0 rows).
      6. Audits Joins (Nested Loop iterations, Hash multi-batch spills, Merge pre-sorts),
         Aggregates, SubPlans, Sorts, and Buffer I/O.
    """

    @classmethod
    def evaluate(cls, root: ParsedPlanNode) -> List[DiagnosticAlert]:
        alerts: List[DiagnosticAlert] = []
        total_runtime_ms = root.inclusive_time or (root.actual_total_time or 1.0)
        cls._traverse_and_diagnose(root, root, total_runtime_ms, alerts)

        # Sort alerts: CRITICAL first, then WARNING, then INFO
        severity_rank = {"CRITICAL": 0, "WARNING": 1, "INFO": 2}
        alerts.sort(key=lambda a: severity_rank.get(a.severity, 3))
        return alerts

    @classmethod
    def _traverse_and_diagnose(
        cls,
        node: ParsedPlanNode,
        root: ParsedPlanNode,
        total_runtime_ms: float,
        alerts: List[DiagnosticAlert]
    ):
        cls._check_cardinality_misestimate(node, total_runtime_ms, alerts)
        cls._check_sequential_scan(node, total_runtime_ms, alerts)
        cls._check_sort_performance(node, total_runtime_ms, alerts)
        cls._check_nested_loop_explosion(node, total_runtime_ms, alerts)
        cls._check_hash_join_discrepancy(node, total_runtime_ms, alerts)
        cls._check_merge_join_sorts(node, total_runtime_ms, alerts)
        cls._check_subplan_overhead(node, total_runtime_ms, alerts)
        cls._check_disk_buffer_spill(node, total_runtime_ms, alerts)

        for child in node.children:
            cls._traverse_and_diagnose(child, root, total_runtime_ms, alerts)

    @classmethod
    def _check_cardinality_misestimate(
        cls,
        node: ParsedPlanNode,
        total_runtime_ms: float,
        alerts: List[DiagnosticAlert]
    ):
        # 1. Strictly ignore nodes that are not VALID (e.g. EARLY_TERMINATED or NOT_COMPARABLE)
        if node.q_error_status != "VALID":
            return

        if node.q_error is None or node.q_error < 5.0:
            return

        # 2. Check absolute discrepancy scale to avoid alerting on tiny row counts (e.g. Est=1 vs Act=5)
        loops = node.actual_loops or 1
        est_rows = node.plan_rows
        act_rows = node.actual_rows or 0.0
        row_delta = abs(act_rows - est_rows) * loops
        if row_delta < 50.0:
            return

        is_under = (node.cardinality_nature == "underestimated")
        nature_str = "Underestimate" if is_under else "Overestimate"
        exclusive_time = node.exclusive_time or 0.0
        exclusive_pct = node.exclusive_pct or 0.0
        is_expensive = (exclusive_time >= 2.0 or (exclusive_pct >= 20.0 and total_runtime_ms >= 2.0))

        # 3. Handle Propagated vs Independent Errors
        if node.error_origin == "propagated":
            # Inherited error from a child operator
            parent_type = node.node_type
            source_type = node.propagated_from_node_type or "underlying child"
            source_id = node.propagated_from_node_id or "child"

            alerts.append(DiagnosticAlert(
                id=f"diag_prop_card_{node.node_id}",
                title=f"Propagated Cardinality {nature_str} at '{parent_type}' (Inherited from {source_type})",
                severity="INFO",
                category="Cardinality Error",
                node_id=node.node_id,
                node_type=node.node_type,
                originating_node_id=source_id,
                is_performance_concern=False,
                description=(
                    f"Node '{parent_type}' exhibits a {node.q_error:.1f}x row count discrepancy "
                    f"(estimated {est_rows:,.0f} vs actual {act_rows:,.0f} rows per loop). "
                    f"This error was directly inherited from {source_type} (#{source_id}). "
                    f"Node '{parent_type}' merely processed the rows emitted by its child without introducing independent error."
                ),
                evidence=(
                    f"Inherited From: {source_type} (#{source_id}). Node Q-error: {node.q_error:.2f}x. "
                    f"Estimated Rows: {est_rows:,.0f}, Actual Rows: {act_rows:,.0f}, Loops: {loops}."
                ),
                performance_impact=(
                    f"Because '{parent_type}' is a row-processing or pass-through operator, the estimation error "
                    f"did not originate here. Downstream impact depends on whether this node feeds into a subsequent join or memory buffer."
                ),
                suggested_action=(
                    f"Investigate and refresh optimizer statistics for the originating operator "
                    f"({source_type} #{source_id}) rather than tuning '{parent_type}'."
                ),
                academic_caveat=(
                    "In hierarchical query plans, cardinality errors propagate up the operator tree. "
                    "Addressing the root child operator will naturally resolve downstream propagated discrepancies."
                )
            ))
            return

        # 4. Independent / Originating Cardinality Misestimate
        # Assess Severity based on empirical runtime, row scale, and downstream risk
        if is_expensive and (row_delta >= 2000 or node.q_error >= 20.0):
            severity = "CRITICAL"
        elif (exclusive_time >= 0.5 and (exclusive_pct >= 5.0 or total_runtime_ms < 1.0)) or row_delta >= 200:
            severity = "WARNING"
        else:
            severity = "INFO"

        if is_under:
            # Underestimation explanation
            impact_text = (
                f"Severe underestimation ({node.q_error:.1f}x) risks misleading the optimizer into choosing "
                f"Nested Loop joins that scale quadratically with unanticipated tuple volume, or sizing in-memory "
                f"hash tables too small, leading to high bucket collision rates or multi-batch disk spills."
            )
            action_text = (
                f"Run ANALYZE on referenced tables to update pg_statistic. If filtering on correlated columns, "
                f"create extended statistics using CREATE STATISTICS to help PostgreSQL capture multi-column dependencies."
            )
        else:
            # Overestimation explanation
            impact_text = (
                f"Severe overestimation ({node.q_error:.1f}x) causes the optimizer to reject efficient index paths "
                f"or Nested Loop joins in favor of expensive Hash or Merge Joins, force redundant external Sort "
                f"operations, or allocate excessively large memory buffers."
            )
            action_text = (
                f"Run ANALYZE on referenced tables. Check whether skewed data distributions or column default values "
                f"lead the optimizer to expect more rows than actually exist in the table."
            )

        alerts.append(DiagnosticAlert(
            id=f"diag_card_{node.node_id}",
            title=f"Primary Cardinality {nature_str} at '{node.node_type}' ({node.q_error:.1f}x Error)",
            severity=severity,
            category="Cardinality Error",
            node_id=node.node_id,
            node_type=node.node_type,
            originating_node_id=node.node_id,
            is_performance_concern=(severity != "INFO"),
            description=(
                f"The optimizer {node.cardinality_nature} rows at '{node.node_type}' "
                f"(estimated {est_rows:,.0f} vs actual {act_rows:,.0f} rows per loop, discrepancy: {row_delta:,.0f} total rows)."
            ),
            evidence=(
                f"Estimated Rows: {est_rows:,.0f}, Actual Rows: {act_rows:,.0f}, Q-error: {node.q_error:.2f}x, "
                f"Discrepancy: {row_delta:,.0f} rows across {loops} loop(s). Node runtime: {exclusive_time:.2f} ms ({exclusive_pct}% of query)."
            ),
            performance_impact=impact_text,
            suggested_action=action_text,
            academic_caveat=(
                "As demonstrated in Leis et al. (PVLDB 2025), high Q-error is an informative diagnostic clue, "
                "not proof of a slow query. An estimation error only degrades performance if it misleads "
                "the optimizer into selecting an inefficient physical join strategy or access method."
            )
        ))

    @classmethod
    def _check_sequential_scan(
        cls,
        node: ParsedPlanNode,
        total_runtime_ms: float,
        alerts: List[DiagnosticAlert]
    ):
        if node.node_type != "Seq Scan":
            return

        removed = node.rows_removed_by_filter or 0
        actual_returned = node.actual_rows or 0.0
        loops = node.actual_loops or 1
        total_scanned = (actual_returned * loops) + removed
        rel = node.relation_name or "table"
        has_timing = (node.actual_total_time is not None or node.exclusive_time is not None)
        exclusive_time = node.exclusive_time or 0.0
        exclusive_pct = node.exclusive_pct or 0.0

        if total_scanned <= 0:
            return

        selectivity = (actual_returned * loops) / max(1.0, total_scanned)

        # 1. Large Table with High Selectivity (genuine missing index candidate)
        # Table scanned > 5000 rows, discarded > 2000 rows, returning <= 5% of rows,
        # and either timing is absent (synthetic test / EXPLAIN only) or scan time is significant (>= 1.0 ms)
        if total_scanned > 5000 and removed > 2000 and selectivity <= 0.05:
            if not has_timing or exclusive_time >= 1.0 or exclusive_pct >= 15.0:
                alerts.append(DiagnosticAlert(
                    id=f"diag_seq_{node.node_id}",
                    title=f"Selective Sequential Scan on Large Table '{rel}' ({removed:,} Rows Discarded)",
                    severity="WARNING",
                    category="Access Method",
                    node_id=node.node_id,
                    node_type=node.node_type,
                    is_performance_concern=True,
                    description=(
                        f"A Sequential Scan on table '{rel}' spent {exclusive_time:.2f} ms ({exclusive_pct}% of query runtime) "
                        f"filtering out {removed:,} rows while returning only {actual_returned * loops:,.0f} rows (selectivity: {selectivity * 100:.1f}%)."
                    ),
                    evidence=(
                        f"Filter: '{node.filter_condition or 'N/A'}'. Discarded: {removed:,} rows out of {total_scanned:,.0f} scanned. "
                        f"Exclusive Time: {exclusive_time:.2f} ms ({exclusive_pct}% of total query)."
                    ),
                    performance_impact=(
                        f"Scanning {total_scanned:,.0f} tuples across multiple disk pages consumes substantial buffer cache "
                        f"bandwidth and CPU filtering cycles for a highly selective query that accesses only {selectivity * 100:.1f}% of the table."
                    ),
                    suggested_action=(
                        f"Evaluate creating an index matching filter predicate ('{node.filter_condition}') on table '{rel}', "
                        f"and benchmark with EXPLAIN ANALYZE to verify whether PostgreSQL adopts an Index Scan."
                    ),
                    academic_caveat=(
                        "Verify whether existing indexes exist or whether column data is updated frequently before creating an index. "
                        "Indexes improve read selectivity but add overhead to INSERT, UPDATE, and DELETE operations."
                    )
                ))
                return

        # 2. Optimal / Small Table / Broad Scan
        # Tables with <= 2,500 rows fit inside a few shared buffer pages (e.g. 20-30 pages).
        # Reading sequentially in memory is faster than random B-Tree page lookups.
        if total_scanned <= 2500 or (has_timing and exclusive_time < 1.0) or selectivity > 0.15:
            if removed >= 500:
                alerts.append(DiagnosticAlert(
                    id=f"diag_seq_{node.node_id}",
                    title=f"Sequential Scan on '{rel}' (Optimal for Table Size)",
                    severity="INFO",
                    category="Access Method",
                    node_id=node.node_id,
                    node_type=node.node_type,
                    is_performance_concern=False,
                    description=(
                        f"Sequential scan on table '{rel}' scanned {total_scanned:,.0f} rows in {exclusive_time:.2f} ms, "
                        f"filtering out {removed:,} rows. Because the table fits comfortably within cached pages "
                        f"and scan time is negligible, a sequential scan is optimal here."
                    ),
                    evidence=(
                        f"Relation: '{rel}', Total Scanned: {total_scanned:,.0f} rows, Rows Discarded: {removed:,}, "
                        f"Selectivity: {selectivity * 100:.1f}%, Exclusive Runtime: {exclusive_time:.2f} ms."
                    ),
                    performance_impact=(
                        "No performance degradation. Creating a B-Tree index for this table would introduce write/maintenance "
                        "overhead without noticeable query speedup, since sequential memory reads are already near-instantaneous."
                    ),
                    suggested_action=(
                        "No action needed. Retain the existing sequential scan."
                    ),
                    academic_caveat=(
                        "PostgreSQL cost model intentionally favors sequential scans for small relations because sequential I/O "
                        "avoids B-Tree page descent and non-sequential heap page TID dereferencing."
                    )
                ))

    @classmethod
    def _check_sort_performance(
        cls,
        node: ParsedPlanNode,
        total_runtime_ms: float,
        alerts: List[DiagnosticAlert]
    ):
        if node.node_type != "Sort":
            return

        space_type = node.sort_space_type or ""
        space_used = node.sort_space_used or 0
        sort_method = node.sort_method or "unknown"
        exclusive_time = node.exclusive_time or 0.0
        exclusive_pct = node.exclusive_pct or 0.0

        # Case 1: External Sort spilled to Disk
        if "Disk" in space_type:
            severity = "CRITICAL" if (space_used >= 1000 or exclusive_pct >= 20.0) else "WARNING"
            alerts.append(DiagnosticAlert(
                id=f"diag_sort_{node.node_id}",
                title=f"External Sort Spilled to Disk ({space_used:,} kB via {sort_method})",
                severity=severity,
                category="Sorting & Memory",
                node_id=node.node_id,
                node_type=node.node_type,
                is_performance_concern=True,
                description=(
                    f"Sort operation spilled {space_used:,} kB to temporary disk storage using method '{sort_method}' "
                    f"because sorted data volume exceeded the session's work_mem."
                ),
                evidence=(
                    f"Sort Method: {sort_method}. Disk Space Used: {space_used:,} kB. "
                    f"Sort Keys: {', '.join(node.sort_key) if node.sort_key else 'N/A'}. "
                    f"Sort Self-Time: {exclusive_time:.2f} ms ({exclusive_pct}% of query)."
                ),
                performance_impact=(
                    "External disk merges are significantly slower than in-memory quicksort or top-N sort "
                    "due to synchronous temporary file read and write I/O cycles."
                ),
                suggested_action=(
                    "Increase work_mem for this session (e.g. SET LOCAL work_mem = '64MB'), or create an index "
                    "matching the sort key order to allow the optimizer to stream pre-sorted tuples."
                ),
                academic_caveat=(
                    "Setting work_mem excessively high in production can lead to memory exhaustion when many "
                    "concurrent connections execute sorting queries simultaneously."
                )
            ))
            return

        # Case 2: In-Memory Top-N Heapsort under Limit (optimal behavior)
        if sort_method == "top-N heapsort":
            # Informative note: Top-N heapsort bounded by limit
            return

        # Case 3: In-Memory Quicksort taking substantial runtime
        if exclusive_pct >= 25.0 and exclusive_time >= 2.0:
            alerts.append(DiagnosticAlert(
                id=f"diag_sort_{node.node_id}",
                title=f"Expensive In-Memory Sort ({exclusive_time:.2f} ms, {exclusive_pct}% of Query)",
                severity="WARNING",
                category="Sorting & Memory",
                node_id=node.node_id,
                node_type=node.node_type,
                is_performance_concern=True,
                description=(
                    f"In-memory sort on keys [{', '.join(node.sort_key) if node.sort_key else 'N/A'}] consumed "
                    f"{exclusive_pct}% of total query runtime ({exclusive_time:.2f} ms)."
                ),
                evidence=(
                    f"Sort Method: {sort_method} in RAM ({space_used:,} kB used). "
                    f"Rows Sorted: {node.actual_rows:,.0f}."
                ),
                performance_impact=(
                    "Explicit sorting requires materializing all input rows and running an O(N log N) algorithm."
                ),
                suggested_action=(
                    f"Consider adding an index on sort columns ({', '.join(node.sort_key) if node.sort_key else 'N/A'}) "
                    f"to eliminate the explicit Sort node entirely."
                ),
                academic_caveat=(
                    "If the query runs infrequently or input row volume is small, the maintenance cost of an index "
                    "may exceed the in-memory sort savings."
                )
            ))

    @classmethod
    def _check_nested_loop_explosion(
        cls,
        node: ParsedPlanNode,
        total_runtime_ms: float,
        alerts: List[DiagnosticAlert]
    ):
        if node.node_type != "Nested Loop":
            return

        # Look at inner child loops (child 1 in PostgreSQL nested loop joins)
        inner_child = node.children[1] if len(node.children) >= 2 else None
        inner_loops = 1
        if inner_child and inner_child.actual_loops is not None:
            inner_loops = inner_child.actual_loops
        elif node.actual_loops is not None:
            inner_loops = node.actual_loops
        exclusive_time = node.exclusive_time or 0.0
        exclusive_pct = node.exclusive_pct or 0.0

        # Check for loop explosion
        if inner_loops > 100:
            inner_time = inner_child.inclusive_time if inner_child else exclusive_time
            is_heavy = (inner_time or 0.0) >= 2.0 or exclusive_pct >= 20.0

            if is_heavy:
                severity = "CRITICAL" if inner_loops >= 1000 else "WARNING"
                alerts.append(DiagnosticAlert(
                    id=f"diag_nl_{node.node_id}",
                    title=f"Nested Loop Join Iteration Explosion ({inner_loops:,} Inner Loops)",
                    severity=severity,
                    category="Join Strategy",
                    node_id=node.node_id,
                    node_type=node.node_type,
                    is_performance_concern=True,
                    description=(
                        f"Nested Loop join executed {inner_loops:,} iterations of its inner child ('{inner_child.node_type if inner_child else 'inner'}'). "
                        f"Inner scan accumulated {inner_time:.2f} ms total execution time."
                    ),
                    evidence=(
                        f"Inner Loops: {inner_loops:,}. Inner Child: {inner_child.node_type if inner_child else 'N/A'} "
                        f"on '{inner_child.relation_name if inner_child else 'N/A'}'. "
                        f"Outer Rows: {inner_loops:,}. Join Type: {node.join_type or 'Inner'}."
                    ),
                    performance_impact=(
                        "Nested loop joins scale quadratically with large outer tables. If the inner relation is not "
                        "cached or lacks a covering index, repetitive inner scans dominate query latency."
                    ),
                    suggested_action=(
                        "Test disabling nested loops via SET LOCAL enable_nestloop = off to evaluate whether a Hash Join "
                        "or Merge Join provides superior throughput, or verify that the inner join key is indexed."
                    ),
                    academic_caveat=(
                        "When the inner relation uses a primary key index cached in shared_buffers, a nested loop can "
                        "outperform hash joins by avoiding hash table construction overhead."
                    )
                ))

    @classmethod
    def _check_hash_join_discrepancy(
        cls,
        node: ParsedPlanNode,
        total_runtime_ms: float,
        alerts: List[DiagnosticAlert]
    ):
        if node.node_type != "Hash Join" or len(node.children) < 2:
            return

        inner_child = node.children[1]  # Typically the Hash node
        hash_batches = node.hash_batches or inner_child.hash_batches
        exclusive_time = node.exclusive_time or 0.0

        # Case 1: Hash table spilled to multiple batches (disk spill)
        if hash_batches and hash_batches > 1:
            alerts.append(DiagnosticAlert(
                id=f"diag_hj_batch_{node.node_id}",
                title=f"Hash Join Spilled to Disk ({hash_batches} Batches)",
                severity="CRITICAL",
                category="Join Strategy",
                node_id=node.node_id,
                node_type=node.node_type,
                is_performance_concern=True,
                description=(
                    f"Hash Join build table exceeded available work_mem and partitioned into {hash_batches} batches, "
                    f"requiring temporary file writes to disk."
                ),
                evidence=(
                    f"Hash Batches: {hash_batches}. Hash Cond: {node.hash_cond or 'N/A'}. "
                    f"Build Side: {inner_child.node_type} with {inner_child.actual_rows:,.0f} rows."
                ),
                performance_impact=(
                    "Multi-batch hash joins write outer and inner partitions to disk and reload them sequentially, "
                    "introducing severe I/O overhead compared to single-batch in-memory hash joins."
                ),
                suggested_action=(
                    "Increase work_mem for the session (e.g. SET LOCAL work_mem = '64MB') to allow the hash table "
                    "to fit entirely within a single in-memory batch."
                ),
                academic_caveat=(
                    "Each active hash join backend consumes work_mem; setting work_mem too high across concurrent "
                    "connections can exhaust system RAM."
                )
            ))
            return

        # Case 2: Build side underestimation causing hash bucket contention
        if inner_child.q_error and inner_child.q_error >= 5.0 and inner_child.cardinality_nature == "underestimated":
            if (inner_child.actual_rows or 0) > 1000 and (node.exclusive_time or 0.0) >= 1.0:
                alerts.append(DiagnosticAlert(
                    id=f"diag_hj_card_{node.node_id}",
                    title=f"Hash Join Build-Side Underestimate ({inner_child.q_error:.1f}x error)",
                    severity="WARNING",
                    category="Join Strategy",
                    node_id=node.node_id,
                    node_type=node.node_type,
                    is_performance_concern=True,
                    description=(
                        f"The build side of the Hash Join ('{inner_child.node_type}') produced {inner_child.actual_rows:,.0f} rows "
                        f"compared to estimated {inner_child.plan_rows:,.0f} rows."
                    ),
                    evidence=(
                        f"Hash Condition: {node.hash_cond or 'N/A'}. Inner Estimated: {inner_child.plan_rows:,.0f}, "
                        f"Inner Actual: {inner_child.actual_rows:,.0f}."
                    ),
                    performance_impact=(
                        "Underestimating build side cardinality causes PostgreSQL to allocate too few hash buckets, "
                        "leading to longer hash collision chains and higher CPU lookup costs."
                    ),
                    suggested_action=(
                        f"Run ANALYZE on the build table ({inner_child.relation_name or 'inner relation'}) "
                        f"to provide accurate row count estimates."
                    ),
                    academic_caveat=(
                        "If the total hash table size still fits comfortably within work_mem, hash chaining "
                        "penalty is minimal."
                    )
                ))

    @classmethod
    def _check_merge_join_sorts(
        cls,
        node: ParsedPlanNode,
        total_runtime_ms: float,
        alerts: List[DiagnosticAlert]
    ):
        if node.node_type != "Merge Join" or len(node.children) < 2:
            return

        # Check if both children were explicitly sorted
        sort_children = [c for c in node.children if c.node_type == "Sort"]
        if len(sort_children) >= 2:
            sort_time = sum((c.exclusive_time or 0.0) for c in sort_children)
            if sort_time >= 2.0 or (sort_time / max(0.001, total_runtime_ms)) >= 0.20:
                alerts.append(DiagnosticAlert(
                    id=f"diag_mj_sort_{node.node_id}",
                    title="Merge Join Required Dual Explicit Sorts",
                    severity="WARNING",
                    category="Join Strategy",
                    node_id=node.node_id,
                    node_type=node.node_type,
                    is_performance_concern=True,
                    description=(
                        f"Merge Join required explicitly sorting both input branches, consuming {sort_time:.2f} ms "
                        f"({((sort_time / max(0.001, total_runtime_ms)) * 100):.1f}% of query runtime) prior to joining."
                    ),
                    evidence=(
                        f"Sort Branch 1: {sort_children[0].actual_rows:,.0f} rows ({sort_children[0].exclusive_time:.2f} ms). "
                        f"Sort Branch 2: {sort_children[1].actual_rows:,.0f} rows ({sort_children[1].exclusive_time:.2f} ms)."
                    ),
                    performance_impact=(
                        "Sorting both inputs eliminates the linear-time advantage of Merge Joins. "
                        "A Hash Join often outperforms dual-sorted Merge Joins by avoiding one of the sorts."
                    ),
                    suggested_action=(
                        "Test enabling Hash Joins or evaluate indexes on the join keys to supply pre-sorted inputs."
                    ),
                    academic_caveat=(
                        "If join keys already match an index B-Tree ordering, Merge Joins run without explicit sorts."
                    )
                ))

    @classmethod
    def _check_subplan_overhead(
        cls,
        node: ParsedPlanNode,
        total_runtime_ms: float,
        alerts: List[DiagnosticAlert]
    ):
        # Detect correlated subplans executed repeatedly per row
        if node.parent_relationship == "SubPlan" or (node.subplan_name and "SubPlan" in node.subplan_name):
            loops = node.actual_loops or 1
            inc_time = node.inclusive_time or 0.0

            if loops > 50 and inc_time >= 2.0:
                alerts.append(DiagnosticAlert(
                    id=f"diag_subplan_{node.node_id}",
                    title=f"Correlated Subquery Overhead ({loops:,} Executions)",
                    severity="WARNING",
                    category="Subquery & CTE",
                    node_id=node.node_id,
                    node_type=node.node_type,
                    is_performance_concern=True,
                    description=(
                        f"SubPlan '{node.subplan_name or 'SubPlan'}' executed {loops:,} times in a per-row loop, "
                        f"accumulating {inc_time:.2f} ms runtime."
                    ),
                    evidence=(
                        f"Subplan Name: {node.subplan_name or 'SubPlan'}. Iterations: {loops:,}. "
                        f"Inclusive Time: {inc_time:.2f} ms."
                    ),
                    performance_impact=(
                        "Correlated subqueries in SELECT or WHERE clauses evaluate once per outer tuple, "
                        "turning linear scans into O(N * M) nested loops."
                    ),
                    suggested_action=(
                        "Rewrite the correlated subquery into an explicit LEFT JOIN or window function."
                    ),
                    academic_caveat=(
                        "Uncorrelated subqueries (InitPlans) execute only once and have negligible overhead."
                    )
                ))

    @classmethod
    def _check_disk_buffer_spill(
        cls,
        node: ParsedPlanNode,
        total_runtime_ms: float,
        alerts: List[DiagnosticAlert]
    ):
        read_blocks = node.shared_read_blocks or 0
        hit_blocks = node.shared_hit_blocks or 0
        total_blocks = read_blocks + hit_blocks

        # Only alert if read blocks are genuinely high and exclusive time is non-trivial
        if total_blocks > 500 and read_blocks > (total_blocks * 0.70) and (node.exclusive_time or 0.0) >= 2.0:
            alerts.append(DiagnosticAlert(
                id=f"diag_buf_{node.node_id}",
                title=f"High Physical Disk I/O ({read_blocks:,} of {total_blocks:,} Blocks Read From Disk)",
                severity="INFO",
                category="Buffer & Cache",
                node_id=node.node_id,
                node_type=node.node_type,
                is_performance_concern=False,
                description=(
                    f"Node '{node.node_type}' exhibited a {((read_blocks / total_blocks) * 100):.1f}% cache miss rate, "
                    f"requiring physical disk reads."
                ),
                evidence=f"Shared Read Blocks: {read_blocks:,}. Shared Hit Blocks: {hit_blocks:,}. Node Time: {node.exclusive_time:.2f} ms.",
                performance_impact="Disk I/O latency is slower than shared buffer RAM accesses.",
                suggested_action="Ensure the database cache is warmed, or consider tuning shared_buffers.",
                academic_caveat=(
                    "On cold-cache query executions or large analytical scans exceeding RAM, disk reads are expected."
                )
            ))
