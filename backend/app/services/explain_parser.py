from typing import Dict, Any, List, Tuple, Optional
from ..models.schemas import ParsedPlanNode

class ExplainParser:
    """
    Parses PostgreSQL EXPLAIN (FORMAT JSON) and EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)
    hierarchical outputs into structured, analyzable plan trees.
    Calculates inclusive and exclusive execution times, loop metrics, buffer stats,
    and identifies expensive bottleneck operators.
    """

    @classmethod
    def parse(cls, explain_json: Any) -> Tuple[ParsedPlanNode, float, float]:
        """
        Parses root EXPLAIN JSON.
        Returns: (root_plan_node, planning_time_ms, execution_time_ms)
        """
        if isinstance(explain_json, list) and len(explain_json) > 0:
            root_entry = explain_json[0]
        elif isinstance(explain_json, dict):
            root_entry = explain_json
        else:
            raise ValueError(f"Invalid EXPLAIN JSON structure: expected list or dict, got {type(explain_json)}")

        raw_plan = root_entry.get("Plan", {})
        planning_time = float(root_entry.get("Planning Time", 0.0))
        execution_time = float(root_entry.get("Execution Time", 0.0))

        counter = [0]
        parsed_root = cls._parse_node(raw_plan, counter)
        cls._calculate_exclusive_times(parsed_root)
        cls._tag_expensive_operators(parsed_root, execution_time or (parsed_root.inclusive_time or 1.0))

        return parsed_root, planning_time, execution_time

    @classmethod
    def _parse_node(cls, raw: Dict[str, Any], counter: List[int]) -> ParsedPlanNode:
        node_idx = counter[0]
        counter[0] += 1
        node_id = f"node_{node_idx}"

        node_type = raw.get("Node Type", "Unknown")
        startup_cost = float(raw.get("Startup Cost", 0.0))
        total_cost = float(raw.get("Total Cost", 0.0))
        plan_rows = float(raw.get("Plan Rows", 0.0))
        plan_width = int(raw.get("Plan Width", 0))

        actual_startup_time = float(raw["Actual Startup Time"]) if "Actual Startup Time" in raw else None
        actual_total_time = float(raw["Actual Total Time"]) if "Actual Total Time" in raw else None
        actual_rows = float(raw["Actual Rows"]) if "Actual Rows" in raw else None
        actual_loops = int(raw["Actual Loops"]) if "Actual Loops" in raw else None

        # Inclusive time accounts for loop count: Actual Total Time * Actual Loops
        inclusive_time = None
        total_actual_rows = None
        total_estimated_rows = None

        if actual_total_time is not None and actual_loops is not None:
            inclusive_time = round(actual_total_time * actual_loops, 3)
            total_actual_rows = round(actual_rows * actual_loops, 1) if actual_rows is not None else None
            total_estimated_rows = round(plan_rows * actual_loops, 1)
        elif actual_rows is not None:
            total_actual_rows = float(actual_rows)
            total_estimated_rows = float(plan_rows)

        # Buffer statistics
        shared_hit = int(raw.get("Shared Hit Blocks", 0)) if "Shared Hit Blocks" in raw else None
        shared_read = int(raw.get("Shared Read Blocks", 0)) if "Shared Read Blocks" in raw else None
        shared_dirtied = int(raw.get("Shared Dirtied Blocks", 0)) if "Shared Dirtied Blocks" in raw else None
        shared_written = int(raw.get("Shared Written Blocks", 0)) if "Shared Written Blocks" in raw else None

        # Recursively parse child nodes
        raw_children = raw.get("Plans", [])
        children: List[ParsedPlanNode] = [
            cls._parse_node(child_raw, counter) for child_raw in raw_children
        ]

        # Extract sort key list
        sort_key_raw = raw.get("Sort Key")
        sort_key: Optional[List[str]] = None
        if isinstance(sort_key_raw, list):
            sort_key = [str(k) for k in sort_key_raw]
        elif sort_key_raw is not None:
            sort_key = [str(sort_key_raw)]

        sort_space_used = int(raw["Sort Space Used"]) if "Sort Space Used" in raw else None
        sort_space_type = raw.get("Sort Space Type")

        # Hash details
        hash_batches = int(raw["Hash Batches"]) if "Hash Batches" in raw else (int(raw["Batches"]) if "Batches" in raw else None)
        hash_buckets = int(raw["Hash Buckets"]) if "Hash Buckets" in raw else None
        peak_mem = int(raw["Peak Memory Usage"]) if "Peak Memory Usage" in raw else None

        # Subplan & parallel details
        parent_relationship = raw.get("Parent Relationship")
        subplan_name = raw.get("Subplan Name")
        parallel_aware = bool(raw.get("Parallel Aware", False))
        workers_planned = int(raw["Workers Planned"]) if "Workers Planned" in raw else None
        workers_launched = int(raw["Workers Launched"]) if "Workers Launched" in raw else None

        return ParsedPlanNode(
            node_id=node_id,
            node_type=node_type,
            relation_name=raw.get("Relation Name"),
            schema_name=raw.get("Schema"),
            alias=raw.get("Alias"),
            index_name=raw.get("Index Name"),
            startup_cost=startup_cost,
            total_cost=total_cost,
            plan_rows=plan_rows,
            plan_width=plan_width,
            actual_startup_time=actual_startup_time,
            actual_total_time=actual_total_time,
            actual_rows=actual_rows,
            actual_loops=actual_loops,
            total_actual_rows=total_actual_rows,
            total_estimated_rows=total_estimated_rows,
            inclusive_time=inclusive_time,
            exclusive_time=None,
            exclusive_pct=None,
            is_expensive=False,
            expensive_reason=None,
            q_error=None,
            q_error_status="VALID",
            q_error_exclusion_reason=None,
            cardinality_nature=None,
            filter_condition=raw.get("Filter"),
            index_cond=raw.get("Index Cond"),
            hash_cond=raw.get("Hash Cond"),
            rows_removed_by_filter=int(raw["Rows Removed by Filter"]) if "Rows Removed by Filter" in raw else None,
            rows_removed_by_index_recheck=int(raw["Rows Removed by Index Recheck"]) if "Rows Removed by Index Recheck" in raw else None,
            join_type=raw.get("Join Type"),
            sort_key=sort_key,
            sort_method=raw.get("Sort Method"),
            sort_space_used=sort_space_used,
            sort_space_type=sort_space_type,
            shared_hit_blocks=shared_hit,
            shared_read_blocks=shared_read,
            shared_dirtied_blocks=shared_dirtied,
            shared_written_blocks=shared_written,
            parent_relationship=parent_relationship,
            subplan_name=subplan_name,
            parallel_aware=parallel_aware,
            workers_planned=workers_planned,
            workers_launched=workers_launched,
            hash_batches=hash_batches,
            hash_buckets=hash_buckets,
            peak_memory_usage=peak_mem,
            children=children
        )

    @classmethod
    def _calculate_exclusive_times(cls, node: ParsedPlanNode):
        """
        Calculates exclusive execution time for each node by subtracting
        the inclusive times of direct children from the node's inclusive time.
        """
        for child in node.children:
            cls._calculate_exclusive_times(child)

        if node.inclusive_time is not None:
            child_time_sum = sum(
                (child.inclusive_time or 0.0) for child in node.children
            )
            exclusive = max(0.0, node.inclusive_time - child_time_sum)
            node.exclusive_time = round(exclusive, 3)

    @classmethod
    def _tag_expensive_operators(cls, node: ParsedPlanNode, total_runtime_ms: float):
        """
        Tags nodes that represent primary performance bottlenecks (high exclusive time,
        disk spills, or heavy disk reads).
        """
        effective_total = max(0.001, total_runtime_ms)
        if node.exclusive_time is not None:
            pct = round((node.exclusive_time / effective_total) * 100.0, 1)
            node.exclusive_pct = pct

            if pct >= 25.0 and node.exclusive_time > 0.05:
                node.is_expensive = True
                node.expensive_reason = f"Consumes {pct}% of total query runtime ({node.exclusive_time:.2f} ms exclusive self-time)."
            elif node.sort_space_type and "Disk" in node.sort_space_type:
                node.is_expensive = True
                node.expensive_reason = f"External merge sort spilled {node.sort_space_used or 0} kB to disk."
            elif (node.shared_read_blocks or 0) > 300:
                total_blocks = (node.shared_read_blocks or 0) + (node.shared_hit_blocks or 0)
                if total_blocks > 0 and (node.shared_read_blocks / total_blocks) > 0.60:
                    node.is_expensive = True
                    node.expensive_reason = f"High physical disk I/O ({node.shared_read_blocks} blocks read from disk)."

        for child in node.children:
            cls._tag_expensive_operators(child, effective_total)

    @classmethod
    def get_plan_signature(cls, node: ParsedPlanNode) -> str:
        """
        Generates a structural signature string to compare whether two plans
        use the same operator tree, access methods, join types, and sort orders.
        """
        rel = f":{node.relation_name}" if node.relation_name else ""
        idx = f":{node.index_name}" if node.index_name else ""
        jt = f":{node.join_type}" if node.join_type else ""
        sk = f":{','.join(node.sort_key)}" if node.sort_key else ""
        child_sigs = [cls.get_plan_signature(c) for c in node.children]
        children_str = f"({','.join(child_sigs)})" if child_sigs else ""
        return f"{node.node_type}{jt}{rel}{idx}{sk}{children_str}"

    @classmethod
    def diff_plans(cls, base: ParsedPlanNode, cand: ParsedPlanNode) -> List[str]:
        """
        Extracts human-readable structural differences between baseline and candidate plans.
        """
        changes: List[str] = []

        base_ops = cls._collect_operators(base)
        cand_ops = cls._collect_operators(cand)

        # 1. Compare Joins
        base_joins = [op for op in base_ops if "Join" in op["type"]]
        cand_joins = [op for op in cand_ops if "Join" in op["type"]]
        if base_joins and cand_joins:
            base_join_types = [j["type"] for j in base_joins]
            cand_join_types = [j["type"] for j in cand_joins]
            if base_join_types != cand_join_types:
                changes.append(f"Join Strategy: {' + '.join(base_join_types)} → {' + '.join(cand_join_types)}")

        # 2. Compare Scans on Relations
        base_scans = {op["relation"]: op for op in base_ops if op.get("relation")}
        cand_scans = {op["relation"]: op for op in cand_ops if op.get("relation")}
        for rel, b_scan in base_scans.items():
            if rel in cand_scans:
                c_scan = cand_scans[rel]
                if b_scan["type"] != c_scan["type"] or b_scan.get("index") != c_scan.get("index"):
                    b_desc = f"{b_scan['type']}" + (f" ({b_scan['index']})" if b_scan.get("index") else "")
                    c_desc = f"{c_scan['type']}" + (f" ({c_scan['index']})" if c_scan.get("index") else "")
                    changes.append(f"Scan on '{rel}': {b_desc} → {c_desc}")

        # 3. Compare Aggregates
        base_aggs = [op["type"] for op in base_ops if "Aggregate" in op["type"] or "Agg" in op["type"]]
        cand_aggs = [op["type"] for op in cand_ops if "Aggregate" in op["type"] or "Agg" in op["type"]]
        if base_aggs and cand_aggs and base_aggs != cand_aggs:
            changes.append(f"Aggregation: {', '.join(base_aggs)} → {', '.join(cand_aggs)}")

        # 4. Compare Sorts
        base_sorts = [op for op in base_ops if op["type"] == "Sort"]
        cand_sorts = [op for op in cand_ops if op["type"] == "Sort"]
        if len(base_sorts) != len(cand_sorts):
            if len(cand_sorts) > len(base_sorts):
                changes.append(f"Added explicit Sort step ({len(cand_sorts)} vs {len(base_sorts)} in baseline)")
            else:
                changes.append(f"Eliminated explicit Sort step (presorted input)")

        if not changes:
            if cls.get_plan_signature(base) == cls.get_plan_signature(cand):
                changes.append("Identical to Baseline (PostgreSQL selected identical execution plan)")
            else:
                changes.append("Internal pipeline or join order reorganization")

        return changes

    @classmethod
    def _collect_operators(cls, node: ParsedPlanNode) -> List[Dict[str, Any]]:
        ops = [{
            "type": node.node_type,
            "relation": node.relation_name,
            "index": node.index_name,
            "join_type": node.join_type
        }]
        for child in node.children:
            ops.extend(cls._collect_operators(child))
        return ops
