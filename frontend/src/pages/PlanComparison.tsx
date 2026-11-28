import React, { useState } from "react";
import {
  GitCompare,
  Play,
  RotateCw,
  CheckCircle2,
  AlertTriangle,
  Clock,
  ArrowRight,
  TrendingUp,
  Info,
  ShieldCheck,
  Zap,
} from "lucide-react";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  Cell,
} from "recharts";
import {
  BaselinePlanResponse,
  CandidatePlan,
  CandidateEvaluationResult,
} from "../types";
import { evaluateCandidates } from "../api/client";

interface PlanComparisonProps {
  query: string;
  baseline: BaselinePlanResponse | null;
  candidates: CandidatePlan[];
  onNavigateToRecommendations: (
    evaluations: CandidateEvaluationResult[],
    baselineMedianMs: number,
    baselineIqrMs: number,
    baselineStdDevMs: number
  ) => void;
  onNavigateToAnalyzer: () => void;
}

export const PlanComparison: React.FC<PlanComparisonProps> = ({
  query,
  baseline,
  candidates,
  onNavigateToRecommendations,
  onNavigateToAnalyzer,
}) => {
  const [evaluating, setEvaluating] = useState(false);
  const [evaluations, setEvaluations] = useState<CandidateEvaluationResult[]>([]);
  const [warmupRuns, setWarmupRuns] = useState<number>(5);
  const [measuredRuns, setMeasuredRuns] = useState<number>(20);
  const [error, setError] = useState<string | null>(null);

  if (!baseline || candidates.length === 0) {
    return (
      <div className="rounded-lg bg-[#111215] border border-[#1b1d22] p-12 text-center max-w-lg mx-auto my-12">
        <div className="h-10 w-10 rounded-full bg-zinc-800 text-zinc-400 flex items-center justify-center mx-auto mb-3 border border-zinc-700/60">
          <GitCompare className="h-5 w-5" />
        </div>
        <h3 className="text-sm font-semibold text-zinc-100">No Candidate Plans Ready</h3>
        <p className="text-xs text-zinc-400 mt-1.5 leading-relaxed">
          Run an SQL query in the Query Analyzer and select &quot;Compare Candidates&quot; to probe
          PostgreSQL planner variations using transaction-local settings.
        </p>
        <button
          onClick={onNavigateToAnalyzer}
          className="mt-5 inline-flex items-center gap-1.5 px-3.5 py-2 rounded bg-blue-600 text-white text-xs font-medium hover:bg-blue-500 transition-colors shadow-sm"
        >
          Go to Query Analyzer
          <ArrowRight className="h-3.5 w-3.5" />
        </button>
      </div>
    );
  }

  const handleRunEvaluation = async () => {
    setEvaluating(true);
    setError(null);
    try {
      const results = await evaluateCandidates(query, candidates, warmupRuns, measuredRuns);
      setEvaluations(results);
    } catch (err: any) {
      setError(err.message || "Candidate evaluation failed.");
    } finally {
      setEvaluating(false);
    }
  };

  // Extract the baseline evaluation from the results (first entry if returned from backend session)
  const baselineEval = evaluations.find((e) => e.candidate_id === "baseline");
  const candEvalsOnly = evaluations.filter((e) => e.candidate_id !== "baseline");

  const effectiveBaselineMedian = baselineEval ? baselineEval.median_time_ms : baseline.execution_time_ms;
  const effectiveBaselineIqr = baselineEval ? baselineEval.iqr_ms : 0.0;
  const effectiveBaselineStdDev = baselineEval ? baselineEval.std_dev_ms : 0.0;

  // Chart data comparing execution time and variability (IQR)
  const chartData = [
    {
      name: "Baseline (Default)",
      medianMs: effectiveBaselineMedian,
      iqrMs: effectiveBaselineIqr,
      minMs: baselineEval?.min_time_ms ?? effectiveBaselineMedian,
      maxMs: baselineEval?.max_time_ms ?? effectiveBaselineMedian,
      speedup: 1.0,
      isBaseline: true,
      isSignificant: false,
    },
    ...candEvalsOnly.map((ev) => ({
      name: ev.name.replace(" Strategy", "").replace(" Access Paths", ""),
      medianMs: ev.median_time_ms,
      iqrMs: ev.iqr_ms,
      minMs: ev.min_time_ms,
      maxMs: ev.max_time_ms,
      speedup: ev.speedup,
      isBaseline: false,
      isSignificant: ev.is_statistically_significant,
    })),
  ];

  return (
    <div className="space-y-6">
      {/* Header and Control Bar */}
      <div className="rounded-lg bg-[#111215] border border-[#1b1d22] p-5 flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-base font-semibold text-zinc-100">
              Alternative Execution Plan Comparison
            </h1>
          </div>
          <p className="text-xs text-zinc-400 mt-1">
            Generated {candidates.length} candidate strategies using transaction-local planner settings.
          </p>
        </div>

        <div className="flex items-center gap-2.5 flex-wrap">
          <div className="flex items-center gap-1.5 text-xs text-zinc-400 font-mono">
            <span>Warmup:</span>
            <select
              value={warmupRuns}
              onChange={(e) => setWarmupRuns(Number(e.target.value))}
              className="bg-zinc-900 text-zinc-300 border border-zinc-700/80 rounded px-2 py-1 text-xs"
            >
              <option value={3}>3 runs</option>
              <option value={5}>5 runs (standard)</option>
              <option value={10}>10 runs</option>
            </select>
          </div>

          <div className="flex items-center gap-1.5 text-xs text-zinc-400 font-mono">
            <span>Measured:</span>
            <select
              value={measuredRuns}
              onChange={(e) => setMeasuredRuns(Number(e.target.value))}
              className="bg-zinc-900 text-zinc-300 border border-zinc-700/80 rounded px-2 py-1 text-xs"
            >
              <option value={10}>10 runs</option>
              <option value={20}>20 runs (standard)</option>
              <option value={30}>30 runs (rigorous)</option>
            </select>
          </div>

          <button
            onClick={handleRunEvaluation}
            disabled={evaluating}
            className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded bg-blue-600 text-white text-xs font-medium hover:bg-blue-500 disabled:opacity-50 transition-colors shadow-sm"
          >
            {evaluating ? (
              <RotateCw className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Play className="h-3.5 w-3.5" />
            )}
            Benchmark Candidates ({measuredRuns} runs, interleaved)
          </button>

          {evaluations.length > 0 && (
            <button
              onClick={() =>
                onNavigateToRecommendations(
                  candEvalsOnly,
                  effectiveBaselineMedian,
                  effectiveBaselineIqr,
                  effectiveBaselineStdDev
                )
              }
              className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded bg-zinc-800 text-zinc-200 text-xs font-medium hover:bg-zinc-700 hover:text-white transition-colors border border-zinc-700/80"
            >
              View Recommendations
              <ArrowRight className="h-3.5 w-3.5" />
            </button>
          )}
        </div>
      </div>

      {error && (
        <div className="p-3 bg-rose-950/20 border border-rose-900/40 rounded-lg text-xs text-rose-300 font-mono flex items-start gap-2">
          <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5 text-rose-400" />
          <span>{error}</span>
        </div>
      )}

      {/* Speedup & Variability Bar Chart */}
      {evaluations.length > 0 && (
        <div className="rounded-lg bg-[#111215] border border-[#1b1d22] p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-xs font-semibold text-zinc-200 flex items-center gap-2">
              <TrendingUp className="h-3.5 w-3.5 text-emerald-400" />
              Median Execution Time &amp; Variability (ms) across {measuredRuns} Interleaved Runs
            </h2>
            <span className="text-[11px] text-zinc-400 font-mono">
              Baseline Median: {effectiveBaselineMedian.toFixed(2)} ms (IQR: {effectiveBaselineIqr.toFixed(2)} ms)
            </span>
          </div>

          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData} layout="vertical" margin={{ left: 140, right: 20, top: 5, bottom: 5 }}>
                <XAxis type="number" unit=" ms" tick={{ fill: "#71717a", fontSize: 11 }} />
                <YAxis dataKey="name" type="category" tick={{ fill: "#d4d4d8", fontSize: 11 }} width={130} />
                <Tooltip
                  contentStyle={{ backgroundColor: "#0d0e11", borderColor: "#27272a", fontSize: 12, borderRadius: 6 }}
                  formatter={(val: any, name: any, item: any) => [
                    `${Number(val).toFixed(2)} ms (IQR: ${item.payload.iqrMs?.toFixed(2)} ms, Min: ${item.payload.minMs?.toFixed(2)} ms, Max: ${item.payload.maxMs?.toFixed(2)} ms, Speedup: ${item.payload.speedup}x)`,
                    "Median Time",
                  ]}
                />
                <Bar dataKey="medianMs" radius={[0, 3, 3, 0]}>
                  {chartData.map((entry, index) => (
                    <Cell
                      key={`cell-${index}`}
                      fill={
                        entry.isBaseline
                          ? "#3b82f6"
                          : entry.speedup > 1.05 && entry.isSignificant
                          ? "#10b981"
                          : entry.speedup >= 0.95 && entry.speedup <= 1.05
                          ? "#71717a"
                          : "#d97706"
                      }
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>

          <div className="mt-3 flex items-center gap-6 justify-center text-[11px] font-mono text-zinc-400">
            <div className="flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded bg-blue-500" />
              <span>Baseline Reference</span>
            </div>
            <div className="flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded bg-emerald-500" />
              <span>Statistically Faster (&gt; 5% &amp; &gt; Noise)</span>
            </div>
            <div className="flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded bg-zinc-500" />
              <span>Inconclusive (Within Measurement Noise)</span>
            </div>
            <div className="flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded bg-amber-600" />
              <span>Slower</span>
            </div>
          </div>
        </div>
      )}

      {/* Candidate Plan Table with Variability & Structural Changes */}
      <div className="rounded-lg bg-[#111215] border border-[#1b1d22] overflow-hidden">
        <div className="px-5 py-3.5 bg-[#141519] border-b border-[#1b1d22]">
          <h2 className="text-xs font-semibold text-zinc-200">Candidate Strategies &amp; Verification</h2>
          <p className="text-[11px] text-zinc-500 mt-0.5">
            PostgreSQL was probed with transaction-local SET LOCAL flags. Plans with identical operator trees
            to the baseline or earlier candidates are identified and reported.
          </p>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs font-mono">
            <thead className="bg-[#141519] text-zinc-400 border-b border-[#1b1d22]">
              <tr>
                <th className="p-3 font-medium">Candidate Strategy</th>
                <th className="p-3 font-medium">Actual Plan Changes</th>
                <th className="p-3 font-medium">Plan Status</th>
                <th className="p-3 font-medium">Cost</th>
                <th className="p-3 font-medium">Median Runtime</th>
                <th className="p-3 font-medium">Variability (IQR / Spread)</th>
                <th className="p-3 font-medium">Speedup</th>
                <th className="p-3 font-medium">Significance</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1b1d22]">
              {/* Baseline Row */}
              <tr className="bg-blue-950/10">
                <td className="p-3 font-medium text-blue-300">
                  Default PostgreSQL Plan
                  <span className="block text-[10px] text-zinc-500 font-sans">Optimizer baseline</span>
                </td>
                <td className="p-3 text-zinc-400">Baseline operator tree</td>
                <td className="p-3">
                  <span className="px-1.5 py-0.5 rounded text-[10px] bg-blue-500/10 text-blue-400 border border-blue-500/20">
                    Baseline
                  </span>
                </td>
                <td className="p-3 text-zinc-300 tabular">{baseline.total_cost.toFixed(1)}</td>
                <td className="p-3 font-semibold text-zinc-100 tabular">{effectiveBaselineMedian.toFixed(2)} ms</td>
                <td className="p-3 text-zinc-400 tabular">
                  {baselineEval ? `IQR: ${baselineEval.iqr_ms.toFixed(2)} ms [${baselineEval.min_time_ms.toFixed(1)}–${baselineEval.max_time_ms.toFixed(1)}]` : "—"}
                </td>
                <td className="p-3 text-zinc-400 tabular">1.00x</td>
                <td className="p-3 text-emerald-400 flex items-center gap-1">
                  <CheckCircle2 className="h-3 w-3" /> Reference
                </td>
              </tr>

              {/* Candidate Rows */}
              {candidates.map((cand) => {
                const evalResult = candEvalsOnly.find((e) => e.candidate_id === cand.candidate_id);
                const isIdentical = cand.identical_to_baseline || cand.generation_status === "identical";

                return (
                  <tr key={cand.candidate_id} className="hover:bg-white/[0.02] transition-colors">
                    <td className="p-3">
                      <span className="font-medium text-zinc-200 block">{cand.name}</span>
                      <span className="text-[10px] text-zinc-500 font-sans block max-w-xs truncate">
                        {cand.description}
                      </span>
                    </td>
                    <td className="p-3 text-zinc-300 max-w-xs">
                      {cand.structural_changes && cand.structural_changes.length > 0 ? (
                        cand.structural_changes.map((chg, i) => (
                          <div key={i} className="truncate text-[11px] text-zinc-300">
                            &bull; {chg}
                          </div>
                        ))
                      ) : (
                        <span className="text-zinc-500 italic">No structural changes</span>
                      )}
                    </td>
                    <td className="p-3">
                      {isIdentical ? (
                        <span
                          title={cand.structural_changes.join(", ")}
                          className="px-1.5 py-0.5 rounded text-[10px] bg-zinc-800 text-zinc-400 border border-zinc-700/60"
                        >
                          {cand.identical_to_baseline ? "Identical Plan" : "Duplicate Plan"}
                        </span>
                      ) : cand.generation_status === "failed" ? (
                        <span className="px-1.5 py-0.5 rounded text-[10px] bg-rose-950/40 text-rose-300 border border-rose-900/50">
                          Failed
                        </span>
                      ) : (
                        <span className="px-1.5 py-0.5 rounded text-[10px] bg-emerald-950/30 text-emerald-400 border border-emerald-900/40">
                          Distinct Plan
                        </span>
                      )}
                    </td>
                    <td className="p-3 text-zinc-300 tabular">
                      {cand.estimated_cost > 0 ? `${cand.estimated_cost.toFixed(1)}` : "N/A"}
                    </td>
                    <td className="p-3 font-semibold text-zinc-100 tabular">
                      {evalResult ? `${evalResult.median_time_ms.toFixed(2)} ms` : isIdentical ? "Skipped" : "—"}
                    </td>
                    <td className="p-3 text-zinc-400 tabular">
                      {evalResult
                        ? `IQR: ${evalResult.iqr_ms.toFixed(2)} ms [${evalResult.min_time_ms.toFixed(1)}–${evalResult.max_time_ms.toFixed(1)}]`
                        : "—"}
                    </td>
                    <td className="p-3 font-semibold tabular">
                      {evalResult ? (
                        <span
                          className={
                            evalResult.speedup > 1.05 && evalResult.is_statistically_significant
                              ? "text-emerald-400"
                              : evalResult.speedup < 0.95
                              ? "text-amber-400"
                              : "text-zinc-400"
                          }
                        >
                          {evalResult.speedup.toFixed(2)}x
                        </span>
                      ) : (
                        "—"
                      )}
                    </td>
                    <td className="p-3">
                      {evalResult ? (
                        evalResult.is_statistically_significant ? (
                          <span
                            title={evalResult.significance_note}
                            className="text-emerald-400 flex items-center gap-1 text-[11px]"
                          >
                            <CheckCircle2 className="h-3 w-3" /> Significant
                          </span>
                        ) : evalResult.status === "inconclusive" ? (
                          <span
                            title={evalResult.significance_note}
                            className="text-amber-400 flex items-center gap-1 text-[11px]"
                          >
                            <Info className="h-3 w-3" /> Inconclusive
                          </span>
                        ) : evalResult.speedup < 1.0 ? (
                          <span className="text-zinc-500 text-[11px]">Slower</span>
                        ) : (
                          <span className="text-rose-400 text-[11px]">Mismatch</span>
                        )
                      ) : (
                        "—"
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
