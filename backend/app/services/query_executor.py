from typing import Dict, Any, Optional
from ..database.connection import get_db_connection
from .query_validator import validate_read_only_query
from .explain_parser import ExplainParser
from .cardinality_analyzer import CardinalityAnalyzer
from .diagnostic_engine import DiagnosticEngine
from ..models.schemas import BaselinePlanResponse
from ..config import settings

class QueryExecutor:
    """
    Executes and coordinates baseline query analysis against PostgreSQL.
    """

    @classmethod
    def execute_and_analyze(
        cls,
        sql: str,
        timeout_ms: Optional[int] = None,
        analyze: bool = True,
        buffers: bool = True,
        fetch_results: bool = True
    ) -> BaselinePlanResponse:
        # Step 1: Validate read-only safety
        validate_read_only_query(sql)

        # Build EXPLAIN statement
        if analyze:
            if buffers:
                explain_stmt = f"EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) {sql}"
            else:
                explain_stmt = f"EXPLAIN (ANALYZE, FORMAT JSON) {sql}"
        else:
            explain_stmt = f"EXPLAIN (FORMAT JSON) {sql}"

        explain_json = None
        sample_rows = None
        column_names = None
        total_returned_rows = None

        with get_db_connection(timeout_ms=timeout_ms, read_only=True) as conn:
            with conn.cursor() as cur:
                # Execute EXPLAIN
                cur.execute(explain_stmt)
                result_row = cur.fetchone()
                if not result_row:
                    raise RuntimeError("No execution plan returned by PostgreSQL.")
                explain_json = result_row[0]

                # Optionally fetch sample result data for verification and UI
                if fetch_results and analyze:
                    cur.execute(sql)
                    if cur.description:
                        column_names = [col[0] for col in cur.description]
                        raw_rows = cur.fetchmany(settings.MAX_RESULT_ROWS)
                        total_returned_rows = len(raw_rows)
                        # Convert values to JSON-serializable types
                        sample_rows = []
                        for row in raw_rows:
                            serializable_row = [
                                str(val) if val is not None and not isinstance(val, (int, float, bool, str)) else val
                                for val in row
                            ]
                            sample_rows.append(serializable_row)

        # Step 2: Parse execution plan tree
        root_node, planning_time, execution_time = ExplainParser.parse(explain_json)

        # Step 3: Compute cardinality and Q-error metrics
        q_summary = CardinalityAnalyzer.analyze_plan(root_node)

        # Step 4: Run diagnostic rules
        diagnostics = DiagnosticEngine.evaluate(root_node)

        return BaselinePlanResponse(
            query=sql,
            plan_tree=root_node,
            raw_json=explain_json,
            planning_time_ms=round(planning_time, 3),
            execution_time_ms=round(execution_time, 3),
            total_cost=round(root_node.total_cost, 2),
            q_error_summary=q_summary,
            diagnostics=diagnostics,
            row_count=total_returned_rows,
            column_names=column_names,
            sample_rows=sample_rows
        )
