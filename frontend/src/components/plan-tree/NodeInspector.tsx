import React from "react";
import { ParsedPlanNode } from "../../types";
import {
  X,
  Cpu,
  Database,
  Filter,
  Flame,
  Info,
  AlertCircle,
  CheckCircle2,
} from "lucide-react";

interface NodeInspectorProps {
  node: ParsedPlanNode | null;
  onClose: () => void;
}

export const NodeInspector: React.FC<NodeInspectorProps> = ({ node, onClose }) => {
  if (!node) return null;

  const getOperatorDescription = (type: string) => {
    switch (type) {
      case "Seq Scan":
        return "Performs a sequential scan of all heap relation pages, evaluating tuple filters sequentially.";
      case "Index Scan":
        return "Traverses a B-Tree index to retrieve matching tuple TIDs, then fetches the heap pages directly.";
      case "Index Only Scan":
        return "Retrieves qualifying tuples directly from index pages without fetching heap pages (visibility map check).";
      case "Bitmap Index Scan":
        return "Constructs an in-memory bitmap of physical page offsets from index entries.";
      case "Bitmap Heap Scan":
        return "Reads heap pages in physical disk order guided by a prior bitmap index scan.";
      case "Hash Join":
        return "Builds an in-memory hash table from the inner relation, then probes it for each row from the outer relation.";
      case "Nested Loop":
        return "For every qualifying tuple in the outer relation, loops and probes the inner relation.";
      case "Merge Join":
        return "Merges two pre-sorted inputs on equality join keys simultaneously in linear time.";
      case "Sort":
        return "Sorts input tuples by specified sort keys, either in RAM (quicksort / top-N heapsort) or spilling to disk.";
      case "Aggregate":
      case "HashAggregate":
        return "Aggregates grouped rows using an in-memory hash table.";
      case "Limit":
        return "Halts execution of underlying operators once the requested row quota has been emitted.";
      default:
        return "PostgreSQL physical execution plan operator.";
    }
  };

  const loops = node.actual_loops || 1;
  const actualTotalRows =
    node.total_actual_rows !== null && node.total_actual_rows !== undefined
      ? node.total_actual_rows
      : node.actual_rows !== null && node.actual_rows !== undefined
      ? Math.round(node.actual_rows * loops)
      : null;

  return (
    <div className="rounded-lg bg-[#111215] border border-[#1b1d22] p-4 text-xs">
      {/* Header */}
      <div className="flex items-start justify-between pb-3 border-b border-[#1b1d22] mb-3">
        <div>
          <div className="flex items-center gap-2">
            <span className="text-xs font-semibold text-zinc-100">{node.node_type}</span>
            <span className="text-[10px] font-mono text-zinc-500">#{node.node_id}</span>
          </div>
          {node.relation_name && (
            <p className="text-[11px] text-blue-300 font-mono mt-0.5">
              Target: {node.relation_name}
              {node.alias && node.alias !== node.relation_name && ` (${node.alias})`}
            </p>
          )}
        </div>
        <button
          onClick={onClose}
          className="p-1 rounded text-zinc-500 hover:text-zinc-200 hover:bg-zinc-800 transition-colors"
        >
          <X className="h-3.5 w-3.5" />
        </button>
      </div>

      <p className="text-[11px] text-zinc-400 mb-3.5 leading-relaxed">
        {getOperatorDescription(node.node_type)}
      </p>

      {/* Expensive Operator Bottleneck */}
      {node.is_expensive && (
        <div className="mb-3 p-2.5 rounded bg-rose-950/40 border border-rose-900/50 text-[11px] text-rose-300 flex items-start gap-2">
          <Flame className="h-3.5 w-3.5 text-rose-400 shrink-0 mt-0.5" />
          <div>
            <span className="font-semibold block text-rose-200">Execution Bottleneck:</span>
            <span>{node.expensive_reason}</span>
          </div>
        </div>
      )}

      {/* Q-Error Classification Status */}
      {node.error_origin === "propagated" && (
        <div className="mb-3 p-2.5 rounded bg-zinc-900 border border-zinc-800 text-[11px] text-zinc-300 flex items-start gap-2">
          <Info className="h-3.5 w-3.5 text-blue-400 shrink-0 mt-0.5" />
          <div>
            <span className="font-medium block text-zinc-200">
              Propagated Discrepancy (from {node.propagated_from_node_type || "Child"} #{node.propagated_from_node_id}):
            </span>
            <span className="text-[11px] text-zinc-400 leading-relaxed">
              This node inherited its cardinality error from its input. It did not introduce an independent misestimate.
            </span>
          </div>
        </div>
      )}

      {node.error_origin === "independent" && (node.q_error || 1.0) >= 5.0 && node.q_error_status === "VALID" && (
        <div className="mb-3 p-2.5 rounded bg-amber-950/30 border border-amber-900/40 text-[11px] text-amber-300 flex items-start gap-2">
          <AlertCircle className="h-3.5 w-3.5 text-amber-400 shrink-0 mt-0.5" />
          <div>
            <span className="font-medium block text-amber-200">
              Originating Cardinality Misestimate ({node.q_error?.toFixed(1)}x):
            </span>
            <span className="text-[11px] text-zinc-400 leading-relaxed">
              Root-cause estimation divergence originated at this operator.
            </span>
          </div>
        </div>
      )}

      {node.q_error_status === "EARLY_TERMINATED" && (
        <div className="mb-3 p-2.5 rounded bg-zinc-900 border border-zinc-800 text-[11px] text-zinc-300 flex items-start gap-2">
          <Info className="h-3.5 w-3.5 text-zinc-400 shrink-0 mt-0.5" />
          <div>
            <span className="font-medium block text-zinc-200">Early Termination (Parent Limit):</span>
            <span className="text-[11px] text-zinc-400 leading-relaxed">
              {node.q_error_exclusion_reason || "Halted early when parent Limit was satisfied. Excluded from aggregate Q-error."}
            </span>
          </div>
        </div>
      )}

      {node.q_error_status === "NOT_COMPARABLE" && (
        <div className="mb-3 p-2.5 rounded bg-zinc-900 border border-zinc-800 text-[11px] text-zinc-300 flex items-start gap-2">
          <Info className="h-3.5 w-3.5 text-zinc-400 shrink-0 mt-0.5" />
          <div>
            <span className="font-medium block text-zinc-200">Not Directly Comparable:</span>
            <span className="text-[11px] text-zinc-400 leading-relaxed">
              {node.q_error_exclusion_reason || "Zero actual or estimated rows. Ratio undefined."}
            </span>
          </div>
        </div>
      )}

      {/* Grid of Cardinality & Timings */}
      <div className="space-y-3 mb-3 font-mono text-[11px]">
        {/* Cardinality Box */}
        <div className="p-3 rounded bg-[#0d0e11] border border-[#1b1d22]">
          <span className="text-zinc-500 text-[10px] uppercase tracking-wider block mb-2 font-sans font-medium">
            Cardinality
          </span>
          <div className="space-y-1.5">
            <div className="flex justify-between items-baseline">
              <span className="text-zinc-500">Estimated:</span>
              <span className="text-zinc-200 tabular">{node.plan_rows.toLocaleString()}</span>
            </div>
            {node.actual_rows !== null && node.actual_rows !== undefined && (
              <>
                <div className="flex justify-between items-baseline">
                  <span className="text-zinc-500">Actual (Total):</span>
                  <span className="text-zinc-100 font-semibold tabular">
                    {actualTotalRows?.toLocaleString()}
                  </span>
                </div>
                <div className="flex justify-between items-baseline">
                  <span className="text-zinc-500">Actual (per loop):</span>
                  <span className="text-zinc-300 tabular">{node.actual_rows.toLocaleString()}</span>
                </div>
                <div className="flex justify-between items-baseline pt-1.5 border-t border-[#1b1d22]">
                  <span className="text-zinc-500">Q-Error:</span>
                  <span
                    className={`font-semibold tabular ${
                      node.q_error_status !== "VALID"
                        ? "text-zinc-400"
                        : (node.q_error || 1) >= 5
                        ? "text-rose-400"
                        : (node.q_error || 1) >= 2
                        ? "text-amber-400"
                        : "text-emerald-400"
                    }`}
                  >
                    {node.q_error ? `${node.q_error.toFixed(2)}x` : "1.00x"}
                    {node.q_error_status === "EARLY_TERMINATED" && " (Limit)"}
                  </span>
                </div>
              </>
            )}
          </div>
        </div>

        {/* Cost & Timings Box */}
        <div className="p-3 rounded bg-[#0d0e11] border border-[#1b1d22]">
          <span className="text-zinc-500 text-[10px] uppercase tracking-wider block mb-2 font-sans font-medium">
            Cost &amp; Timing
          </span>
          <div className="space-y-1.5">
            <div className="flex justify-between items-baseline">
              <span className="text-zinc-500">Total Cost:</span>
              <span className="text-zinc-200 tabular">{node.total_cost.toFixed(1)} units</span>
            </div>
            {node.inclusive_time !== null && node.inclusive_time !== undefined && (
              <>
                <div className="flex justify-between items-baseline">
                  <span className="text-zinc-500">Inclusive Time:</span>
                  <span className="text-zinc-100 font-semibold tabular">
                    {node.inclusive_time.toFixed(2)} ms
                  </span>
                </div>
                <div className="flex justify-between items-baseline">
                  <span className="text-zinc-500">Exclusive Time:</span>
                  <span className="text-zinc-200 tabular">
                    {node.exclusive_time !== null && node.exclusive_time !== undefined
                      ? `${node.exclusive_time.toFixed(2)} ms`
                      : "—"}
                  </span>
                </div>
                {node.exclusive_pct !== null && node.exclusive_pct !== undefined && (
                  <div className="flex justify-between items-baseline text-[10px]">
                    <span className="text-zinc-500">Self-Time Share:</span>
                    <span className="text-zinc-300 tabular">{node.exclusive_pct}%</span>
                  </div>
                )}
                <div className="flex justify-between items-baseline pt-1.5 border-t border-[#1b1d22]">
                  <span className="text-zinc-500">Loops:</span>
                  <span className="text-zinc-300 tabular">{loops}</span>
                </div>
              </>
            )}
          </div>
        </div>
      </div>

      {/* Filter and Conditions */}
      {(node.filter_condition || node.index_cond || node.hash_cond) && (
        <div className="p-3 rounded bg-[#0d0e11] border border-[#1b1d22] mb-3 text-[11px] font-mono">
          <div className="flex items-center gap-1.5 text-zinc-300 font-medium font-sans mb-1.5">
            <Filter className="h-3 w-3 text-zinc-400" />
            <span>Predicates</span>
          </div>
          {node.filter_condition && (
            <div className="mb-1 text-zinc-400">
              <span className="text-zinc-500">Filter: </span>
              <span className="text-zinc-300">{node.filter_condition}</span>
              {node.rows_removed_by_filter !== null && node.rows_removed_by_filter !== undefined && (
                <span className="text-rose-400 block text-[10px] mt-0.5">
                  Discarded {node.rows_removed_by_filter.toLocaleString()} rows
                </span>
              )}
            </div>
          )}
          {node.index_cond && (
            <div className="mb-1 text-zinc-400">
              <span className="text-indigo-400">Index: </span>
              <span className="text-zinc-300">{node.index_cond}</span>
            </div>
          )}
          {node.hash_cond && (
            <div className="text-zinc-400">
              <span className="text-purple-400">Hash: </span>
              <span className="text-zinc-300">{node.hash_cond}</span>
            </div>
          )}
        </div>
      )}

      {/* Buffer statistics */}
      {(node.shared_hit_blocks !== null || node.shared_read_blocks !== null) && (
        <div className="p-3 rounded bg-[#0d0e11] border border-[#1b1d22] text-[11px] font-mono mb-3">
          <div className="flex items-center gap-1.5 text-zinc-300 font-medium font-sans mb-1.5">
            <Database className="h-3 w-3 text-zinc-400" />
            <span>Buffer Cache I/O</span>
          </div>
          <div className="grid grid-cols-2 gap-2 text-zinc-400">
            <div>
              Cache Hits: <span className="text-zinc-200 tabular">{node.shared_hit_blocks || 0}</span>
            </div>
            <div>
              Disk Reads: <span className="text-zinc-200 tabular">{node.shared_read_blocks || 0}</span>
            </div>
          </div>
        </div>
      )}

      {/* Methodology footnote */}
      <p className="text-[10px] text-zinc-500 leading-relaxed">
        PostgreSQL timings are inclusive. Exclusive self-time isolates this operator. Q-error is aggregated strictly over valid nodes.
      </p>
    </div>
  );
};
