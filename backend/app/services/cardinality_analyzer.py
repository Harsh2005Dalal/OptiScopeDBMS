import math
from typing import List, Dict, Any, Tuple, Optional
from ..models.schemas import ParsedPlanNode, QErrorSummary

class CardinalityAnalyzer:
    """
    Analyzes cardinality estimation errors and computes Q-error across the plan tree.
    Implements a rigorous classification:
      - VALID: Fully executed operator where estimated and actual cardinalities are meaningfully comparable.
      - EARLY_TERMINATED: Operator halted early by a parent Limit or top-N heapsort before completing its scan.
      - NOT_COMPARABLE: Zero actual or zero estimated rows where the ratio is mathematically undefined.
    
    Q-error aggregation (Max, Mean, Geometric Mean) is strictly computed over VALID nodes
    to prevent artificially inflated metrics from early-terminated pipelines.
    """

    @classmethod
    def analyze_plan(cls, root: ParsedPlanNode) -> QErrorSummary:
        """
        Recursively analyzes cardinality across the plan tree, assigns classification
        and Q-error in-place, and computes aggregate metrics over VALID comparable nodes.
        """
        valid_nodes: List[Tuple[ParsedPlanNode, float]] = []
        early_terminated_count = [0]
        not_comparable_count = [0]
        zero_row_cases = [0]

        # Pass context: active_limit_target, active_limit_actual, has_full_pipeline_breaker
        cls._traverse_and_classify(
            node=root,
            active_limit_target=None,
            active_limit_actual=None,
            has_blocking_barrier=False,
            valid_collector=valid_nodes,
            early_counter=early_terminated_count,
            not_comp_counter=not_comparable_count,
            zero_counter=zero_row_cases
        )

        # Bottom-up pass to identify propagated vs independent errors
        cls._identify_error_propagation(root)

        total_evaluated = len(valid_nodes) + early_terminated_count[0] + not_comparable_count[0]

        if not valid_nodes:
            return QErrorSummary(
                max_q_error=1.0,
                mean_q_error=1.0,
                geometric_mean_q_error=1.0,
                total_nodes_evaluated=total_evaluated,
                valid_nodes_count=0,
                early_terminated_nodes_count=early_terminated_count[0],
                not_comparable_nodes_count=not_comparable_count[0],
                problematic_nodes_count=0,
                worst_node=None,
                zero_row_cases=zero_row_cases[0]
            )

        q_errors = [q for _, q in valid_nodes]
        max_q = max(q_errors)
        mean_q = sum(q_errors) / len(q_errors)
        geo_mean = math.exp(sum(math.log(max(1.0, q)) for q in q_errors) / len(q_errors))
        problematic = sum(1 for q in q_errors if q >= 5.0)

        # Identify worst node strictly among VALID nodes
        worst_tuple = max(valid_nodes, key=lambda t: t[1])
        worst_node = worst_tuple[0]
        worst_dict = {
            "node_id": worst_node.node_id,
            "node_type": worst_node.node_type,
            "relation_name": worst_node.relation_name,
            "estimated_rows": worst_node.plan_rows,
            "actual_rows": worst_node.actual_rows,
            "q_error": round(worst_tuple[1], 2),
            "cardinality_nature": worst_node.cardinality_nature,
            "classification": "VALID",
            "error_origin": worst_node.error_origin,
            "propagated_from": worst_node.propagated_from_node_type
        }

        return QErrorSummary(
            max_q_error=round(max_q, 2),
            mean_q_error=round(mean_q, 2),
            geometric_mean_q_error=round(geo_mean, 2),
            total_nodes_evaluated=total_evaluated,
            valid_nodes_count=len(valid_nodes),
            early_terminated_nodes_count=early_terminated_count[0],
            not_comparable_nodes_count=not_comparable_count[0],
            problematic_nodes_count=problematic,
            worst_node=worst_dict,
            zero_row_cases=zero_row_cases[0]
        )

    @classmethod
    def _traverse_and_classify(
        cls,
        node: ParsedPlanNode,
        active_limit_target: Optional[float],
        active_limit_actual: Optional[float],
        has_blocking_barrier: bool,
        valid_collector: List[Tuple[ParsedPlanNode, float]],
        early_counter: List[int],
        not_comp_counter: List[int],
        zero_counter: List[int]
    ):
        est = float(node.plan_rows)
        act = float(node.actual_rows) if node.actual_rows is not None else None
        loops = int(node.actual_loops) if node.actual_loops is not None else 1

        is_limit_node = (node.node_type == "Limit")
        is_top_n_sort = (node.node_type == "Sort" and node.sort_method == "top-N heapsort")
        is_full_sort = (node.node_type == "Sort" and node.sort_method in ("quicksort", "external merge", "external sort"))
        is_hash_build = (node.node_type == "Hash")

        # Determine if this node itself acts as a full pipeline barrier for its descendants
        is_pipeline_barrier = is_full_sort or is_hash_build

        # 1. Determine classification for the current node
        if act is None:
            node.q_error_status = "NOT_COMPARABLE"
            node.q_error_exclusion_reason = "Actual execution row metrics not present (EXPLAIN without ANALYZE)."
            not_comp_counter[0] += 1
        elif act == 0.0 and est == 0.0:
            node.q_error = 1.0
            node.cardinality_nature = "exact"
            node.q_error_status = "VALID"
            valid_collector.append((node, 1.0))
        elif act == 0.0 and est > 0.0:
            node.q_error = round(max(est, 1.0), 2)
            node.cardinality_nature = "zero_actual"
            node.q_error_status = "NOT_COMPARABLE"
            node.q_error_exclusion_reason = "Actual rows produced is 0. Mathematical ratio is undefined; excluded from geometric mean."
            not_comp_counter[0] += 1
            zero_counter[0] += 1
        elif est == 0.0 and act > 0.0:
            node.q_error = round(max(act, 1.0), 2)
            node.cardinality_nature = "zero_estimated"
            node.q_error_status = "NOT_COMPARABLE"
            node.q_error_exclusion_reason = "Estimated rows is 0. Mathematical ratio is undefined; excluded from geometric mean."
            not_comp_counter[0] += 1
        else:
            # Both est > 0 and act > 0
            q_val = est / act if est >= act else act / est
            nature = "exact" if est == act else ("overestimated" if est > act else "underestimated")
            node.q_error = round(q_val, 2)
            node.cardinality_nature = nature

            # Check if this node was early terminated by an active parent Limit
            if is_top_n_sort and active_limit_target is not None:
                # Top-N sort output is capped to the limit requested
                node.q_error_status = "EARLY_TERMINATED"
                node.q_error_exclusion_reason = (
                    f"Top-N heapsort emitted {act:.0f} rows capped by parent Limit ({active_limit_target:.0f} rows requested). "
                    f"Input to sort was fully evaluated; sort output cardinality is artificially bounded."
                )
                early_counter[0] += 1
            elif (
                active_limit_target is not None
                and not has_blocking_barrier
                and not is_limit_node
            ):
                # Streaming descendant under Limit without a blocking sort barrier
                # Did it actually terminate early or did it hit EOF?
                # If the limit reached its target, the streaming child stopped early!
                if active_limit_actual is not None and active_limit_actual >= active_limit_target:
                    # Limit was satisfied, meaning child was halted before EOF
                    node.q_error_status = "EARLY_TERMINATED"
                    node.q_error_exclusion_reason = (
                        f"Execution stopped early because parent Limit satisfied its quota ({active_limit_actual:.0f} rows). "
                        f"Actual {act:.0f} rows reflects truncated stream, while estimated {est:.0f} rows reflects full relation scan."
                    )
                    early_counter[0] += 1
                else:
                    # Child produced fewer rows than Limit quota and ran to completion (hit EOF)
                    node.q_error_status = "VALID"
                    valid_collector.append((node, q_val))
            else:
                node.q_error_status = "VALID"
                valid_collector.append((node, q_val))

        # 2. Update context for descendants
        new_limit_target = active_limit_target
        new_limit_actual = active_limit_actual
        if is_limit_node:
            new_limit_target = est
            new_limit_actual = (act * loops) if act is not None else None

        new_blocking_barrier = has_blocking_barrier or is_pipeline_barrier
        # Note: if a child is inside a Sort node (top-N heapsort or full sort),
        # that child must feed all rows into the sort heap, so the child is NOT early terminated!
        if is_top_n_sort:
            new_blocking_barrier = True

        for child in node.children:
            cls._traverse_and_classify(
                node=child,
                active_limit_target=new_limit_target,
                active_limit_actual=new_limit_actual,
                has_blocking_barrier=new_blocking_barrier,
                valid_collector=valid_collector,
                early_counter=early_counter,
                not_comp_counter=not_comp_counter,
                zero_counter=zero_counter
            )

    @classmethod
    def _identify_error_propagation(cls, node: ParsedPlanNode):
        """
        Bottom-up traversal to determine whether a cardinality estimation error
        originated at this operator (independent) or was inherited from child operators (propagated).
        """
        for child in node.children:
            cls._identify_error_propagation(child)

        # Only evaluate nodes with a meaningful cardinality discrepancy and VALID status
        if node.q_error is None or node.q_error < 2.0 or node.q_error_status != "VALID":
            node.error_origin = "none"
            return

        # Leaf nodes (e.g. Scans, Values) have no children; their error is always independent
        if not node.children:
            node.error_origin = "independent"
            return

        # 1. Row-preserving or passthrough operators
        passthrough_types = {
            "Sort", "Materialize", "Result", "Gather", "Gather Merge",
            "Subquery Scan", "Limit", "Append", "Merge Append", "Incremental Sort"
        }
        if node.node_type in passthrough_types:
            # Check if any child had a notable estimation error
            err_children = [c for c in node.children if (c.q_error or 1.0) >= 2.0 and c.q_error_status == "VALID"]
            if err_children:
                worst_child = max(err_children, key=lambda c: c.q_error or 1.0)
                orig_id = worst_child.propagated_from_node_id or worst_child.node_id
                orig_type = worst_child.propagated_from_node_type or worst_child.node_type
                node.error_origin = "propagated"
                node.propagated_from_node_id = orig_id
                node.propagated_from_node_type = orig_type
            else:
                node.error_origin = "independent"
            return

        # 2. Aggregation operators (Aggregate, HashAggregate, GroupAggregate)
        if "Aggregate" in node.node_type or "Group" in node.node_type:
            child = node.children[0]
            child_q = child.q_error or 1.0
            if child_q >= 2.0 and child.q_error_status == "VALID":
                est_child_rows = max(1.0, float(child.plan_rows))
                act_child_rows = max(1.0, float(child.actual_rows or 1.0))
                est_agg_rows = max(1.0, float(node.plan_rows))
                act_agg_rows = max(1.0, float(node.actual_rows or 1.0))

                planned_reduction = est_agg_rows / est_child_rows
                actual_reduction = act_agg_rows / act_child_rows
                grouping_divergence = max(planned_reduction / actual_reduction, actual_reduction / planned_reduction)

                if grouping_divergence < 2.0:
                    orig_id = child.propagated_from_node_id or child.node_id
                    orig_type = child.propagated_from_node_type or child.node_type
                    node.error_origin = "propagated"
                    node.propagated_from_node_id = orig_id
                    node.propagated_from_node_type = orig_type
                else:
                    node.error_origin = "independent"
            else:
                node.error_origin = "independent"
            return

        # 3. Joins (Hash Join, Nested Loop, Merge Join)
        if "Join" in node.node_type:
            err_children = [c for c in node.children if (c.q_error or 1.0) >= 2.0 and c.q_error_status == "VALID"]
            if not err_children:
                node.error_origin = "independent"
                return

            if len(node.children) >= 2:
                outer_child = node.children[0]
                inner_child = node.children[1]
                est_outer = max(1.0, float(outer_child.plan_rows))
                est_inner = max(1.0, float(inner_child.plan_rows))
                act_outer = max(1.0, float(outer_child.actual_rows or 1.0))
                act_inner = max(1.0, float(inner_child.actual_rows or 1.0))

                planned_sel = float(node.plan_rows) / (est_outer * est_inner)
                adjusted_est = act_outer * act_inner * planned_sel
                act_join = max(1.0, float(node.actual_rows or 1.0))
                adj_q = max(adjusted_est / act_join, act_join / adjusted_est)

                if adj_q < 2.5:
                    worst_child = max(err_children, key=lambda c: c.q_error or 1.0)
                    orig_id = worst_child.propagated_from_node_id or worst_child.node_id
                    orig_type = worst_child.propagated_from_node_type or worst_child.node_type
                    node.error_origin = "propagated"
                    node.propagated_from_node_id = orig_id
                    node.propagated_from_node_type = orig_type
                else:
                    node.error_origin = "independent"
            else:
                node.error_origin = "independent"
            return

        node.error_origin = "independent"

    @staticmethod
    def compute_q_error(est: float, act: float) -> Tuple[float, str]:
        if est <= 0.0 and act <= 0.0:
            return 1.0, "exact"
        elif act <= 0.0:
            return max(est, 1.0), "zero_actual"
        elif est <= 0.0:
            return max(act, 1.0), "zero_estimated"
        elif est == act:
            return 1.0, "exact"
        elif est > act:
            return est / act, "overestimated"
        else:
            return act / est, "underestimated"
