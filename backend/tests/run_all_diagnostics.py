import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.workload.queries import get_workload_queries
from app.services.query_executor import QueryExecutor

queries = get_workload_queries()
for q in queries:
    print(f"\n{'='*30} {q.id}: {q.name} {'='*30}")
    res = QueryExecutor.execute_and_analyze(sql=q.sql, analyze=True, buffers=True)
    print(f"Time: {res.execution_time_ms:.2f}ms | Max Q: {res.q_error_summary.max_q_error}x | Alerts: {len(res.diagnostics)}")
    for d in res.diagnostics:
        print(f"  [{d.severity}] {d.category} - {d.title}")
        print(f"     Node: {d.node_type} (#{d.node_id})")
        print(f"     Desc: {d.description}")
        print(f"     Impact: {d.performance_impact}")
        print(f"     Action: {d.suggested_action}")
