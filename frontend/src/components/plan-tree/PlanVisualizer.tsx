import React, { useState } from "react";
import { ParsedPlanNode } from "../../types";
import {
  ChevronRight,
  ChevronDown,
  Layers,
  AlertCircle,
  HardDrive,
  CheckCircle,
  Clock,
  Flame,
  Info,
} from "lucide-react";

interface PlanVisualizerProps {
  rootNode: ParsedPlanNode;
  selectedNodeId?: string | null;
  onSelectNode: (node: ParsedPlanNode) => void;
}

export const PlanVisualizer: React.FC<PlanVisualizerProps> = ({
  rootNode,
  selectedNodeId,
  onSelectNode,
}) => {
  const [expandedNodes, setExpandedNodes] = useState<Record<string, boolean>>({
    [rootNode.node_id]: true,
  });

  const toggleExpand = (id: string, e: React.MouseEvent) => {
    e.stopPropagation();
    setExpandedNodes((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  const expandAll = () => {
    const all: Record<string, boolean> = {};
    const traverse = (n: ParsedPlanNode) => {
      all[n.node_id] = true;
      n.children.forEach(traverse);
    };
    traverse(rootNode);
    setExpandedNodes(all);
  };

  const collapseAll = () => {
    setExpandedNodes({ [rootNode.node_id]: true });
  };

  return (
    <div className="rounded-lg bg-[#111215] border border-[#1b1d22] overflow-hidden">
      <div className="px-4 py-2.5 bg-[#141519] border-b border-[#1b1d22] flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Layers className="h-3.5 w-3.5 text-zinc-400" />
          <span className="text-xs font-medium text-zinc-200">Execution Plan Tree</span>
          <span className="text-[11px] text-zinc-500 font-mono hidden sm:inline">
            (Hierarchical Operator Pipeline)
          </span>
        </div>
        <div className="flex items-center gap-1.5">
          <button
            onClick={expandAll}
            className="text-[11px] px-2 py-1 rounded bg-zinc-800 text-zinc-300 hover:bg-zinc-700 hover:text-white transition-colors"
          >
            Expand All
          </button>
          <button
            onClick={collapseAll}
            className="text-[11px] px-2 py-1 rounded bg-zinc-800 text-zinc-300 hover:bg-zinc-700 hover:text-white transition-colors"
          >
            Collapse All
          </button>
        </div>
      </div>

      <div className="p-4 overflow-x-auto min-h-[420px]">
        <PlanTreeNodeItem
          node={rootNode}
          selectedNodeId={selectedNodeId}
          onSelectNode={onSelectNode}
          expandedNodes={expandedNodes}
          toggleExpand={toggleExpand}
          depth={0}
        />
      </div>
    </div>
  );
};

interface PlanTreeNodeItemProps {
  node: ParsedPlanNode;
  selectedNodeId?: string | null;
  onSelectNode: (node: ParsedPlanNode) => void;
  expandedNodes: Record<string, boolean>;
  toggleExpand: (id: string, e: React.MouseEvent) => void;
  depth: number;
}

const PlanTreeNodeItem: React.FC<PlanTreeNodeItemProps> = ({
  node,
  selectedNodeId,
  onSelectNode,
  expandedNodes,
  toggleExpand,
  depth,
}) => {
  const isExpanded = expandedNodes[node.node_id] ?? true;
  const isSelected = selectedNodeId === node.node_id;
  const hasChildren = node.children.length > 0;

  // Refined operator tag styling
  const getNodeTypeBadge = (node: ParsedPlanNode) => {
    const type = node.node_type;
    if (type.includes("Scan")) {
      return "bg-blue-500/10 text-blue-300 border-blue-500/20";
    }
    if (type.includes("Join")) {
      return "bg-purple-500/10 text-purple-300 border-purple-500/20";
    }
    if (type.includes("Sort")) {
      return "bg-amber-500/10 text-amber-300 border-amber-500/20";
    }
    if (type.includes("Aggregate") || type.includes("Group")) {
      return "bg-emerald-500/10 text-emerald-300 border-emerald-500/20";
    }
    return "bg-zinc-800 text-zinc-300 border-zinc-700/60";
  };

  // Distinct Q-Error Badge based on classification
  const renderQErrorBadge = () => {
    if (node.q_error_status === "EARLY_TERMINATED") {
      return (
        <span
          title={node.q_error_exclusion_reason || "Truncated early by parent Limit"}
          className="flex items-center gap-1 text-[10px] font-mono px-2 py-0.5 rounded bg-zinc-800 text-zinc-300 border border-zinc-700/60 cursor-help"
        >
          <Info className="h-3 w-3 text-zinc-400" />
          Limit-Cut (Q={node.q_error?.toFixed(1) ?? "—"}x)
        </span>
      );
    }

    if (node.q_error_status === "NOT_COMPARABLE") {
      return (
        <span
          title={node.q_error_exclusion_reason || "Zero actual rows; ratio mathematically undefined"}
          className="flex items-center gap-1 text-[10px] font-mono px-2 py-0.5 rounded bg-zinc-900 text-zinc-500 border border-zinc-800 cursor-help"
        >
          0 Rows
        </span>
      );
    }

    // VALID classification
    if (node.q_error === null || node.q_error === undefined) return null;

    if (node.error_origin === "propagated" && (node.q_error || 1) >= 2.0) {
      return (
        <span
          title={`Inherited row discrepancy from ${node.propagated_from_node_type || "child"} #${node.propagated_from_node_id}`}
          className="flex items-center gap-1 text-[10px] font-mono px-2 py-0.5 rounded bg-zinc-800 text-zinc-300 border border-zinc-700/60 cursor-help"
        >
          <Info className="h-3 w-3 text-zinc-400" />
          Propagated (Q={node.q_error.toFixed(1)}x)
        </span>
      );
    }

    if (node.q_error >= 5.0) {
      return (
        <span className="flex items-center gap-1 text-[10px] font-mono px-2 py-0.5 rounded bg-rose-950/40 text-rose-300 border border-rose-900/60 font-semibold">
          <AlertCircle className="h-3 w-3 text-rose-400" />
          Q={node.q_error.toFixed(1)}x {node.cardinality_nature === "underestimated" ? "Under" : "Over"}
        </span>
      );
    }
    if (node.q_error >= 2.0) {
      return (
        <span className="flex items-center gap-1 text-[10px] font-mono px-2 py-0.5 rounded bg-amber-950/40 text-amber-300 border border-amber-900/50">
          Q={node.q_error.toFixed(1)}x
        </span>
      );
    }
    return (
      <span className="flex items-center gap-1 text-[10px] font-mono px-2 py-0.5 rounded bg-emerald-950/30 text-emerald-400 border border-emerald-900/40">
        <CheckCircle className="h-3 w-3" />
        Q=1.0x
      </span>
    );
  };

  return (
    <div className="flex flex-col">
      <div
        onClick={() => onSelectNode(node)}
        className={`group relative flex items-center justify-between p-3 my-1 rounded-md border transition-all cursor-pointer ${
          isSelected
            ? "bg-[#181920] border-blue-500/80 ring-1 ring-blue-500/40 shadow-sm"
            : "bg-[#141519] border-[#1e2026] hover:border-zinc-700 hover:bg-[#17181e]"
        }`}
        style={{ marginLeft: `${depth * 24}px` }}
      >
        {/* Left operator info */}
        <div className="flex items-center gap-2.5">
          {hasChildren ? (
            <button
              onClick={(e) => toggleExpand(node.node_id, e)}
              className="p-1 rounded text-zinc-400 hover:text-zinc-200 hover:bg-zinc-800 transition-colors"
            >
              {isExpanded ? (
                <ChevronDown className="h-3.5 w-3.5" />
              ) : (
                <ChevronRight className="h-3.5 w-3.5" />
              )}
            </button>
          ) : (
            <div className="w-5 flex justify-center">
              <span className="h-1 w-1 rounded-full bg-zinc-600" />
            </div>
          )}

          <div>
            <div className="flex items-center gap-2 flex-wrap">
              <span
                className={`text-[11px] font-mono font-medium px-1.5 py-0.5 rounded border ${getNodeTypeBadge(
                  node
                )}`}
              >
                {node.node_type}
                {node.join_type && ` [${node.join_type}]`}
                {node.sort_method && ` [${node.sort_method}]`}
              </span>

              {node.relation_name && (
                <span className="text-xs font-mono text-zinc-300">
                  on <span className="text-blue-300 font-medium">{node.relation_name}</span>
                  {node.alias && node.alias !== node.relation_name && (
                    <span className="text-zinc-500"> ({node.alias})</span>
                  )}
                </span>
              )}

              {node.index_name && (
                <span className="text-[10px] font-mono text-indigo-300 bg-indigo-500/10 px-1.5 py-0.5 rounded border border-indigo-500/20">
                  {node.index_name}
                </span>
              )}

              {/* Expensive Bottleneck Indicator */}
              {node.is_expensive && (
                <span
                  title={node.expensive_reason || "Significant performance bottleneck"}
                  className="flex items-center gap-1 text-[10px] font-mono px-1.5 py-0.5 rounded bg-rose-950/50 text-rose-300 border border-rose-900/60"
                >
                  <Flame className="h-3 w-3 text-rose-400" />
                  {node.exclusive_pct ? `${node.exclusive_pct}% runtime` : "Bottleneck"}
                </span>
              )}
            </div>

            {/* Metrics Sub-label: rows, loops, timings */}
            <div className="flex items-center gap-2.5 text-[11px] text-zinc-500 mt-1 font-mono flex-wrap">
              <span>
                Cost <span className="text-zinc-300 tabular">{node.total_cost.toFixed(1)}</span>
              </span>
              <span>&bull;</span>
              <span>
                Rows Est <span className="text-zinc-300 tabular">{node.plan_rows.toLocaleString()}</span>
                {node.actual_rows !== null && node.actual_rows !== undefined && (
                  <>
                    {" "}vs Act{" "}
                    <span
                      className={`tabular ${
                        (node.q_error || 1) >= 5 && node.q_error_status === "VALID"
                          ? "text-rose-400 font-semibold"
                          : "text-zinc-200"
                      }`}
                    >
                      {node.total_actual_rows !== null && node.total_actual_rows !== undefined
                        ? node.total_actual_rows.toLocaleString()
                        : Math.round(node.actual_rows * (node.actual_loops || 1)).toLocaleString()}
                    </span>
                    {(node.actual_loops || 1) > 1 && (
                      <span className="text-[10px] text-zinc-500 ml-1">
                        ({node.actual_rows.toFixed(1)}/lp &times; {node.actual_loops})
                      </span>
                    )}
                  </>
                )}
              </span>
              {node.actual_total_time != null && (
                <>
                  <span>&bull;</span>
                  <span className="flex items-center gap-1 text-zinc-300 tabular">
                    <Clock className="h-3 w-3 text-zinc-500" />
                    {node.inclusive_time != null
                      ? `${node.inclusive_time.toFixed(2)} ms`
                      : `${node.actual_total_time.toFixed(2)} ms`}
                    {node.exclusive_time != null && (
                      <span className="text-[10px] text-zinc-400 ml-0.5">
                        (self: {node.exclusive_time.toFixed(2)} ms)
                      </span>
                    )}
                  </span>
                </>
              )}
            </div>
          </div>
        </div>

        {/* Right tags: Q-Error and Disk Spill alerts */}
        <div className="flex items-center gap-2">
          {node.sort_space_type && node.sort_space_type.includes("Disk") && (
            <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-rose-950/40 text-rose-300 border border-rose-900/50 flex items-center gap-1">
              <HardDrive className="h-3 w-3 text-rose-400" />
              Spill {node.sort_space_used} kB
            </span>
          )}
          {renderQErrorBadge()}
        </div>
      </div>

      {/* Render children recursively */}
      {hasChildren && isExpanded && (
        <div className="border-l border-zinc-800/80 ml-5 pl-1 my-0.5">
          {node.children.map((child) => (
            <PlanTreeNodeItem
              key={child.node_id}
              node={child}
              selectedNodeId={selectedNodeId}
              onSelectNode={onSelectNode}
              expandedNodes={expandedNodes}
              toggleExpand={toggleExpand}
              depth={depth + 1}
            />
          ))}
        </div>
      )}
    </div>
  );
};
