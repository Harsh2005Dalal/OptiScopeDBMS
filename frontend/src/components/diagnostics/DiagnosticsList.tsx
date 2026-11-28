import React, { useState } from "react";
import { DiagnosticAlert } from "../../types";
import {
  AlertTriangle,
  AlertCircle,
  Info,
  ChevronDown,
  ChevronRight,
  ShieldCheck,
  Lightbulb,
} from "lucide-react";

interface DiagnosticsListProps {
  diagnostics: DiagnosticAlert[];
  onSelectNode?: (nodeId: string) => void;
}

export const DiagnosticsList: React.FC<DiagnosticsListProps> = ({
  diagnostics,
  onSelectNode,
}) => {
  const [expandedId, setExpandedId] = useState<string | null>(
    diagnostics.length > 0 ? diagnostics[0].id : null
  );

  if (diagnostics.length === 0) {
    return (
      <div className="rounded-lg bg-[#0d0e11] border border-[#1b1d22] p-6 text-center">
        <div className="h-8 w-8 rounded-full bg-emerald-950/40 text-emerald-400 flex items-center justify-center mx-auto mb-2 border border-emerald-900/40">
          <ShieldCheck className="h-4 w-4" />
        </div>
        <h4 className="text-xs font-semibold text-zinc-200">No Diagnostic Alerts Detected</h4>
        <p className="text-xs text-zinc-500 mt-1 max-w-sm mx-auto">
          The query plan does not exhibit severe cardinality errors, disk spills, or suspicious scan-to-filter ratios.
        </p>
      </div>
    );
  }

  const getSeverityBadge = (severity: string) => {
    switch (severity) {
      case "CRITICAL":
        return {
          badge: "bg-rose-950/40 text-rose-300 border-rose-900/60",
          icon: AlertCircle,
          border: "border-rose-900/50",
        };
      case "WARNING":
        return {
          badge: "bg-amber-950/40 text-amber-300 border-amber-900/50",
          icon: AlertTriangle,
          border: "border-amber-900/40",
        };
      default:
        return {
          badge: "bg-zinc-800 text-zinc-300 border-zinc-700/60",
          icon: Info,
          border: "border-zinc-700/40",
        };
    }
  };

  return (
    <div className="space-y-2">
      {diagnostics.map((diag) => {
        const isExpanded = expandedId === diag.id;
        const style = getSeverityBadge(diag.severity);
        const Icon = style.icon;

        return (
          <div
            key={diag.id}
            className={`rounded-md bg-[#0d0e11] border transition-colors ${
              isExpanded ? style.border : "border-[#1b1d22] hover:border-zinc-700"
            }`}
          >
            <div
              onClick={() => setExpandedId(isExpanded ? null : diag.id)}
              className="p-3 cursor-pointer flex items-center justify-between"
            >
              <div className="flex items-center gap-2.5">
                <div className={`p-1 rounded border ${style.badge}`}>
                  <Icon className="h-3.5 w-3.5" />
                </div>
                <div>
                  <div className="flex items-center gap-1.5">
                    <span className="text-[10px] font-mono uppercase tracking-wider text-zinc-500">
                      {diag.category}
                    </span>
                    {diag.node_type && (
                      <span className="text-[10px] font-mono px-1 py-0.2 rounded bg-zinc-800 text-zinc-400">
                        {diag.node_type}
                      </span>
                    )}
                  </div>
                  <h4 className="text-xs font-medium text-zinc-200 mt-0.5">{diag.title}</h4>
                </div>
              </div>

              <div className="flex items-center gap-2">
                {diag.originating_node_id && diag.originating_node_id !== diag.node_id && (
                  <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-zinc-800 text-zinc-400 border border-zinc-700/60 hidden sm:inline">
                    Inherited from #{diag.originating_node_id}
                  </span>
                )}
                <span className={`text-[10px] font-mono px-1.5 py-0.5 rounded border ${style.badge}`}>
                  {diag.severity}
                </span>
                {isExpanded ? (
                  <ChevronDown className="h-3.5 w-3.5 text-zinc-500" />
                ) : (
                  <ChevronRight className="h-3.5 w-3.5 text-zinc-500" />
                )}
              </div>
            </div>

            {isExpanded && (
              <div className="px-3.5 pb-3.5 pt-2 border-t border-[#1b1d22] space-y-2.5 text-xs">
                <div>
                  <p className="text-zinc-300 leading-relaxed text-xs">{diag.description}</p>
                </div>

                <div className="p-2.5 rounded bg-[#111215] border border-[#1b1d22] font-mono text-[11px]">
                  <span className="text-zinc-500 block mb-0.5">Plan Evidence:</span>
                  <span className="text-blue-300">{diag.evidence}</span>
                </div>

                <div>
                  <span className="text-zinc-400 font-medium block mb-0.5">
                    {diag.is_performance_concern === false ? "Technical Context:" : "Why It Matters:"}
                  </span>
                  <p className="text-zinc-300 leading-relaxed">{diag.performance_impact}</p>
                </div>

                <div>
                  <span className="text-zinc-400 font-medium block mb-0.5 flex items-center gap-1">
                    <Lightbulb className="h-3 w-3 text-amber-400" />
                    Suggested Action:
                  </span>
                  <p className="text-zinc-300 leading-relaxed">{diag.suggested_action}</p>
                </div>

                <div className="p-2 rounded bg-zinc-900 border border-zinc-800 text-zinc-400 text-[11px] leading-relaxed">
                  <strong className="text-zinc-300">Academic Caveat: </strong>
                  {diag.academic_caveat}
                </div>
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
};
