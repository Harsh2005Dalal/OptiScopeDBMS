import React, { useState, useEffect } from "react";
import {
  Play,
  RotateCw,
  GitCompare,
  Layers,
  Clock,
  AlertTriangle,
  CheckCircle2,
  Table,
  FileCode,
  Sparkles,
  ChevronDown,
  Terminal,
} from "lucide-react";
import { executeQuery, generateCandidates, fetchWorkloadQueries } from "../api/client";
import { BaselinePlanResponse, ParsedPlanNode, CandidatePlan, WorkloadQuery } from "../types";
import { PlanVisualizer } from "../components/plan-tree/PlanVisualizer";
import { NodeInspector } from "../components/plan-tree/NodeInspector";
import { DiagnosticsList } from "../components/diagnostics/DiagnosticsList";

interface QueryAnalyzerProps {
  initialQuery?: string;
  onCandidatesGenerated?: (query: string, baseline: BaselinePlanResponse, candidates: CandidatePlan[]) => void;
}

export const QueryAnalyzer: React.FC<QueryAnalyzerProps> = ({
  initialQuery,
  onCandidatesGenerated,
}) => {
  const [sql, setSql] = useState<string>(
    initialQuery ||
      `SELECT 
    c.segment,
    c.city,
    COUNT(o.id) AS total_orders,
    AVG(o.total_amount) AS avg_order_value,
    SUM(o.total_amount) AS aggregate_revenue
FROM customers c
JOIN orders o ON c.id = o.customer_id
WHERE c.country = 'USA'
  AND c.segment IN ('VIP', 'Enterprise')
  AND c.credit_tier = 'Tier1'
  AND o.status = 'COMPLETED'
  AND o.total_amount > 200.00
GROUP BY c.segment, c.city
HAVING COUNT(o.id) > 2
ORDER BY aggregate_revenue DESC;`
  );

  const [loading, setLoading] = useState(false);
  const [generatingCandidates, setGeneratingCandidates] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [baselineResult, setBaselineResult] = useState<BaselinePlanResponse | null>(null);
  const [selectedNode, setSelectedNode] = useState<ParsedPlanNode | null>(null);
  const [activeBottomTab, setActiveBottomTab] = useState<"diagnostics" | "results" | "json">("diagnostics");
  const [workloadQueries, setWorkloadQueries] = useState<WorkloadQuery[]>([]);

  useEffect(() => {
    if (initialQuery) {
      setSql(initialQuery);
    }
    fetchWorkloadQueries().then(setWorkloadQueries).catch(() => {});
  }, [initialQuery]);

  const handleExecute = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await executeQuery(sql, true, true);
      setBaselineResult(res);
      setSelectedNode(res.plan_tree);
    } catch (err: any) {
      setError(err.message || "Query execution failed.");
    } finally {
      setLoading(false);
    }
  };

  const handleGenerateCandidates = async () => {
    if (!baselineResult) {
      await handleExecute();
    }
    setGeneratingCandidates(true);
    setError(null);
    try {
      const candidates = await generateCandidates(sql);
      if (onCandidatesGenerated && baselineResult) {
        onCandidatesGenerated(sql, baselineResult, candidates);
      }
    } catch (err: any) {
      setError(err.message || "Failed to generate candidate plans.");
    } finally {
      setGeneratingCandidates(false);
    }
  };

  const loadSampleQuery = (e: React.ChangeEvent<HTMLSelectElement>) => {
    const qid = e.target.value;
    const found = workloadQueries.find((q) => q.id === qid);
    if (found) {
      setSql(found.sql.trim());
      setBaselineResult(null);
      setSelectedNode(null);
    }
  };

  return (
    <div className="space-y-6">
      {/* Editor & Control Toolbar */}
      <div className="rounded-lg bg-[#111215] border border-[#1b1d22] overflow-hidden">
        {/* Top Control Bar */}
        <div className="px-4 py-2.5 bg-[#141519] border-b border-[#1b1d22] flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Terminal className="h-3.5 w-3.5 text-zinc-400" />
            <span className="text-xs font-medium text-zinc-200">SQL Query Editor</span>
            <span className="text-[11px] text-zinc-500 font-mono hidden sm:inline">
              (Read-Only Safe Execution)
            </span>
          </div>

          <div className="flex items-center gap-2">
            {/* Sample Query Dropdown */}
            <select
              onChange={loadSampleQuery}
              defaultValue=""
              className="text-xs bg-zinc-900 text-zinc-300 border border-zinc-700/80 rounded px-2.5 py-1.5 focus:outline-none focus:border-zinc-500"
            >
              <option value="" disabled>
                Load Benchmark Query...
              </option>
              {workloadQueries.map((q) => (
                <option key={q.id} value={q.id}>
                  {q.id}: {q.name}
                </option>
              ))}
            </select>

            <button
              onClick={handleExecute}
              disabled={loading}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded bg-blue-600 text-white text-xs font-medium hover:bg-blue-500 disabled:opacity-50 transition-colors shadow-sm"
            >
              {loading ? (
                <RotateCw className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Play className="h-3.5 w-3.5" />
              )}
              Run EXPLAIN ANALYZE
            </button>

            <button
              onClick={handleGenerateCandidates}
              disabled={generatingCandidates || !baselineResult}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded bg-zinc-800 text-zinc-200 text-xs font-medium hover:bg-zinc-700 disabled:opacity-40 transition-colors border border-zinc-700/80"
            >
              {generatingCandidates ? (
                <RotateCw className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <GitCompare className="h-3.5 w-3.5 text-zinc-400" />
              )}
              Compare Candidates
            </button>
          </div>
        </div>

        {/* Query Input Area */}
        <div className="p-4 bg-[#0d0e11]">
          <textarea
            value={sql}
            onChange={(e) => setSql(e.target.value)}
            rows={7}
            className="w-full bg-transparent border-0 p-0 text-xs font-mono text-zinc-200 focus:outline-none resize-y leading-relaxed selection:bg-blue-600/30 selection:text-white"
            placeholder="Enter read-only SELECT or CTE query..."
            spellCheck={false}
          />
        </div>

        {error && (
          <div className="p-3 bg-rose-950/20 border-t border-rose-900/40 text-xs text-rose-300 font-mono flex items-start gap-2">
            <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5 text-rose-400" />
            <span>{error}</span>
          </div>
        )}
      </div>

      {/* Baseline Execution Metrics Strip */}
      {baselineResult && (
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 bg-[#111215] border border-[#1b1d22] rounded-lg divide-y sm:divide-y-0 sm:divide-x divide-[#1b1d22]">
          <div className="p-4">
            <span className="text-[11px] text-zinc-500 font-mono block">Execution Time</span>
            <div className="mt-1 flex items-baseline gap-1">
              <span className="text-lg font-semibold text-emerald-400 font-mono tabular">
                {baselineResult.execution_time_ms.toFixed(2)}
              </span>
              <span className="text-xs text-zinc-500 font-mono">ms</span>
            </div>
          </div>

          <div className="p-4">
            <span className="text-[11px] text-zinc-500 font-mono block">Planning Time</span>
            <div className="mt-1 flex items-baseline gap-1">
              <span className="text-lg font-semibold text-zinc-200 font-mono tabular">
                {baselineResult.planning_time_ms.toFixed(2)}
              </span>
              <span className="text-xs text-zinc-500 font-mono">ms</span>
            </div>
          </div>

          <div className="p-4">
            <span className="text-[11px] text-zinc-500 font-mono block">Optimizer Cost</span>
            <div className="mt-1 flex items-baseline gap-1">
              <span className="text-lg font-semibold text-zinc-200 font-mono tabular">
                {baselineResult.total_cost.toFixed(1)}
              </span>
              <span className="text-xs text-zinc-500 font-mono">units</span>
            </div>
          </div>

          <div className="p-4">
            <div className="flex items-center justify-between">
              <span className="text-[11px] text-zinc-500 font-mono block">Max Q-Error</span>
              <span className="text-[10px] text-zinc-500 font-mono">(valid)</span>
            </div>
            <div className="mt-1 flex items-baseline gap-1">
              <span
                className={`text-lg font-semibold font-mono tabular ${
                  baselineResult.q_error_summary.max_q_error >= 5
                    ? "text-rose-400"
                    : "text-zinc-200"
                }`}
              >
                {baselineResult.q_error_summary.max_q_error.toFixed(2)}x
              </span>
            </div>
            <span className="text-[10px] text-zinc-500 block truncate font-mono mt-0.5">
              {baselineResult.q_error_summary.valid_nodes_count} valid
              {baselineResult.q_error_summary.early_terminated_nodes_count > 0 &&
                `, ${baselineResult.q_error_summary.early_terminated_nodes_count} limit-cut`}
            </span>
          </div>

          <div className="p-4">
            <span className="text-[11px] text-zinc-500 font-mono block">Geo Mean Q</span>
            <div className="mt-1 flex items-baseline gap-1">
              <span className="text-lg font-semibold text-zinc-200 font-mono tabular">
                {baselineResult.q_error_summary.geometric_mean_q_error.toFixed(2)}x
              </span>
            </div>
            <span className="text-[10px] text-zinc-500 block font-mono mt-0.5">
              exp(mean(ln(Q)))
            </span>
          </div>

          <div className="p-4">
            <span className="text-[11px] text-zinc-500 font-mono block">Diagnostics</span>
            <div className="mt-1 flex items-baseline gap-1">
              <span
                className={`text-lg font-semibold font-mono ${
                  baselineResult.diagnostics.length > 0 ? "text-amber-400" : "text-emerald-400"
                }`}
              >
                {baselineResult.diagnostics.length}
              </span>
              <span className="text-xs text-zinc-500 font-mono">alerts</span>
            </div>
          </div>
        </div>
      )}

      {/* Plan Visualizer Tree + Node Inspector Split View */}
      {baselineResult && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 items-start">
          <div className="lg:col-span-2">
            <PlanVisualizer
              rootNode={baselineResult.plan_tree}
              selectedNodeId={selectedNode?.node_id}
              onSelectNode={setSelectedNode}
            />
          </div>

          <div className="lg:col-span-1 sticky top-20">
            <NodeInspector node={selectedNode} onClose={() => setSelectedNode(null)} />
          </div>
        </div>
      )}

      {/* Bottom Tabs: Diagnostics, Results Preview, Raw JSON */}
      {baselineResult && (
        <div className="rounded-lg bg-[#111215] border border-[#1b1d22] overflow-hidden">
          <div className="flex border-b border-[#1b1d22] px-4 bg-[#141519]">
            <button
              onClick={() => setActiveBottomTab("diagnostics")}
              className={`py-3 px-4 text-xs font-medium flex items-center gap-2 border-b-2 transition-colors ${
                activeBottomTab === "diagnostics"
                  ? "border-blue-500 text-zinc-100"
                  : "border-transparent text-zinc-400 hover:text-zinc-200"
              }`}
            >
              <AlertTriangle className="h-3.5 w-3.5" />
              Diagnostics ({baselineResult.diagnostics.length})
            </button>

            <button
              onClick={() => setActiveBottomTab("results")}
              className={`py-3 px-4 text-xs font-medium flex items-center gap-2 border-b-2 transition-colors ${
                activeBottomTab === "results"
                  ? "border-blue-500 text-zinc-100"
                  : "border-transparent text-zinc-400 hover:text-zinc-200"
              }`}
            >
              <Table className="h-3.5 w-3.5" />
              Sample Result Tuples ({baselineResult.row_count || 0})
            </button>

            <button
              onClick={() => setActiveBottomTab("json")}
              className={`py-3 px-4 text-xs font-medium flex items-center gap-2 border-b-2 transition-colors ${
                activeBottomTab === "json"
                  ? "border-blue-500 text-zinc-100"
                  : "border-transparent text-zinc-400 hover:text-zinc-200"
              }`}
            >
              <FileCode className="h-3.5 w-3.5" />
              Raw EXPLAIN JSON
            </button>
          </div>

          <div className="p-5">
            {activeBottomTab === "diagnostics" && (
              <DiagnosticsList diagnostics={baselineResult.diagnostics} />
            )}

            {activeBottomTab === "results" && (
              <div>
                {baselineResult.sample_rows && baselineResult.sample_rows.length > 0 ? (
                  <div className="overflow-x-auto max-h-96">
                    <table className="w-full text-left text-xs font-mono">
                      <thead className="bg-[#141519] text-zinc-400 border-b border-[#1b1d22] sticky top-0">
                        <tr>
                          {baselineResult.column_names?.map((col, idx) => (
                            <th key={idx} className="p-2.5 font-medium">
                              {col}
                            </th>
                          ))}
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[#1b1d22]">
                        {baselineResult.sample_rows.map((row, rIdx) => (
                          <tr key={rIdx} className="hover:bg-white/[0.02] transition-colors">
                            {row.map((cell, cIdx) => (
                              <td key={cIdx} className="p-2.5 text-zinc-300 truncate max-w-xs">
                                {cell === null ? (
                                  <span className="text-zinc-600 italic">&lt;NULL&gt;</span>
                                ) : (
                                  String(cell)
                                )}
                              </td>
                            ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <p className="text-xs text-zinc-500">Query returned 0 rows.</p>
                )}
              </div>
            )}

            {activeBottomTab === "json" && (
              <pre className="p-4 rounded bg-[#0d0e11] border border-[#1b1d22] text-[11px] font-mono text-zinc-300 overflow-x-auto max-h-96 leading-relaxed">
                {JSON.stringify(baselineResult.raw_json, null, 2)}
              </pre>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
