import React, { useState, useEffect } from "react";
import {
  Sparkles,
  CheckCircle2,
  AlertTriangle,
  ShieldCheck,
  XCircle,
  RotateCw,
  ArrowRight,
  Info,
} from "lucide-react";
import {
  CandidateEvaluationResult,
  OptimizationRecommendation,
} from "../types";
import { fetchRecommendation } from "../api/client";

interface RecommendationsProps {
  evaluations: CandidateEvaluationResult[];
  baselineMedianMs: number;
  baselineIqrMs?: number;
  baselineStdDevMs?: number;
  onNavigateToAnalyzer: () => void;
}

export const Recommendations: React.FC<RecommendationsProps> = ({
  evaluations,
  baselineMedianMs,
  baselineIqrMs = 0.0,
  baselineStdDevMs = 0.0,
  onNavigateToAnalyzer,
}) => {
  const [recommendation, setRecommendation] = useState<OptimizationRecommendation | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [checkRegression, setCheckRegression] = useState(true);

  useEffect(() => {
    if (evaluations.length > 0 && baselineMedianMs > 0) {
      loadRecommendation();
    }
  }, [evaluations, baselineMedianMs, baselineIqrMs, baselineStdDevMs, checkRegression]);

  const loadRecommendation = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchRecommendation(
        baselineMedianMs,
        evaluations,
        checkRegression,
        baselineIqrMs,
        baselineStdDevMs
      );
      setRecommendation(res);
    } catch (err: any) {
      setError(err.message || "Failed to generate recommendation.");
    } finally {
      setLoading(false);
    }
  };

  if (evaluations.length === 0 || baselineMedianMs <= 0) {
    return (
      <div className="rounded-lg bg-[#111215] border border-[#1b1d22] p-12 text-center max-w-lg mx-auto my-12">
        <div className="h-10 w-10 rounded-full bg-zinc-800 text-zinc-400 flex items-center justify-center mx-auto mb-3 border border-zinc-700/60">
          <Sparkles className="h-5 w-5" />
        </div>
        <h3 className="text-sm font-semibold text-zinc-100">No Evaluation Data</h3>
        <p className="text-xs text-zinc-400 mt-1.5 leading-relaxed">
          Run a query in the Query Analyzer and benchmark candidate plans in the Plan Comparison view to receive evidence-based recommendations.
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

  const getConfidenceBadge = (confidence: string) => {
    switch (confidence) {
      case "HIGH":
        return "bg-emerald-950/40 text-emerald-300 border-emerald-900/60";
      case "INCONCLUSIVE":
        return "bg-amber-950/40 text-amber-300 border-amber-900/50";
      case "REJECTED":
        return "bg-rose-950/40 text-rose-300 border-rose-900/60";
      default:
        return "bg-zinc-800 text-zinc-300 border-zinc-700/60";
    }
  };

  return (
    <div className="space-y-6">
      {/* Title & Regression Toggle */}
      <div className="rounded-lg bg-[#111215] border border-[#1b1d22] p-5 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-base font-semibold text-zinc-100">
            Evidence-Based Plan Recommendation
          </h1>
          <p className="text-xs text-zinc-400 mt-1">
            Recommends an alternative plan only when repeated measurements prove an empirical runtime gain
            distinguishable from noise, result equivalence is verified, and the workload regression guard passes.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <label className="flex items-center gap-2 text-xs text-zinc-300 font-mono cursor-pointer">
            <input
              type="checkbox"
              checked={checkRegression}
              onChange={(e) => setCheckRegression(e.target.checked)}
              className="rounded bg-zinc-900 border-zinc-700 text-blue-600 focus:ring-0"
            />
            <span>Workload Regression Guard</span>
          </label>

          <button
            onClick={loadRecommendation}
            disabled={loading}
            className="p-1.5 rounded bg-zinc-800 text-zinc-400 hover:text-white hover:bg-zinc-700 transition-colors"
          >
            <RotateCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
          </button>
        </div>
      </div>

      {error && (
        <div className="p-3 bg-rose-950/20 border border-rose-900/40 rounded-lg text-xs text-rose-300 font-mono flex items-start gap-2">
          <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5 text-rose-400" />
          <span>{error}</span>
        </div>
      )}

      {recommendation && (
        <>
          {/* Main Recommendation Banner */}
          <div
            className={`rounded-lg border p-6 ${
              recommendation.is_recommended
                ? "bg-[#111513] border-emerald-900/50"
                : recommendation.confidence === "INCONCLUSIVE"
                ? "bg-[#161410] border-amber-900/50"
                : recommendation.confidence === "REJECTED"
                ? "bg-[#161113] border-rose-900/50"
                : "bg-[#111215] border-[#1b1d22]"
            }`}
          >
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div className="space-y-2 max-w-2xl">
                <div>
                  <span
                    className={`text-[11px] font-mono px-2 py-0.5 rounded border inline-flex items-center gap-1.5 ${getConfidenceBadge(
                      recommendation.confidence
                    )}`}
                  >
                    {recommendation.is_recommended ? (
                      <>
                        <CheckCircle2 className="h-3 w-3" /> Optimization Recommended (Confidence: HIGH)
                      </>
                    ) : recommendation.confidence === "INCONCLUSIVE" ? (
                      <>
                        <Info className="h-3 w-3" /> Inconclusive (Within Measurement Noise)
                      </>
                    ) : recommendation.confidence === "REJECTED" ? (
                      <>
                        <AlertTriangle className="h-3 w-3" /> Rejected by Workload Regression Guard
                      </>
                    ) : (
                      <>
                        <CheckCircle2 className="h-3 w-3" /> Retain Default PostgreSQL Plan
                      </>
                    )}
                  </span>
                </div>

                <h2 className="text-lg font-semibold text-zinc-100 tracking-tight">
                  {recommendation.recommendation_title}
                </h2>
                <p className="text-xs text-zinc-400 leading-relaxed">
                  {recommendation.recommendation_reason}
                </p>
              </div>

              {/* Speedup and Gap Metrics */}
              <div className="flex items-center gap-4 bg-[#0d0e11] px-4 py-3 rounded-md border border-[#1b1d22] font-mono">
                <div>
                  <span className="text-[10px] text-zinc-500 block uppercase">Speedup</span>
                  <span
                    className={`text-xl font-semibold tabular ${
                      recommendation.speedup > 1.05 && recommendation.is_recommended
                        ? "text-emerald-400"
                        : "text-zinc-200"
                    }`}
                  >
                    {recommendation.speedup.toFixed(2)}x
                  </span>
                </div>
                <div className="h-7 w-px bg-[#1b1d22]" />
                <div>
                  <span className="text-[10px] text-zinc-500 block uppercase">Empirical Gap</span>
                  <span className="text-xl font-semibold text-zinc-200 tabular">
                    {recommendation.empirical_candidate_gap.toFixed(2)}
                  </span>
                </div>
              </div>
            </div>

            {/* Supporting Plan Evidence */}
            <div className="mt-5 pt-4 border-t border-[#1b1d22]">
              <span className="text-[11px] font-medium text-zinc-300 uppercase tracking-wider block mb-2 font-mono">
                Supporting Empirical Evidence:
              </span>
              <ul className="space-y-1 text-xs text-zinc-400">
                {recommendation.supporting_evidence.map((ev, i) => (
                  <li key={i} className="flex items-start gap-2">
                    <span className="text-zinc-500">&bull;</span>
                    <span>{ev}</span>
                  </li>
                ))}
              </ul>
            </div>
          </div>

          {/* Workload Regression Guard Results */}
          {recommendation.regression_details.length > 0 && (
            <div className="rounded-lg bg-[#111215] border border-[#1b1d22] overflow-hidden">
              <div className="px-5 py-3.5 bg-[#141519] border-b border-[#1b1d22] flex items-center justify-between">
                <div>
                  <h3 className="text-xs font-semibold text-zinc-200 flex items-center gap-2">
                    <ShieldCheck className="h-3.5 w-3.5 text-zinc-400" />
                    Workload Regression Guard Analysis
                  </h3>
                  <p className="text-[11px] text-zinc-500 mt-0.5">
                    Evaluates whether the candidate planner configuration degrades performance on other queries in the workload.
                  </p>
                </div>
                <span
                  className={`text-[10px] font-mono px-2 py-0.5 rounded border ${
                    recommendation.regression_checks_passed
                      ? "bg-emerald-950/40 text-emerald-400 border-emerald-900/50"
                      : "bg-rose-950/40 text-rose-400 border-rose-900/50"
                  }`}
                >
                  {recommendation.regression_checks_passed ? "All Checks Passed" : "Regression Detected"}
                </span>
              </div>

              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs font-mono">
                  <thead className="bg-[#141519] text-zinc-400 border-b border-[#1b1d22]">
                    <tr>
                      <th className="p-3 font-medium">Query</th>
                      <th className="p-3 font-medium">Baseline Runtime</th>
                      <th className="p-3 font-medium">Candidate Runtime</th>
                      <th className="p-3 font-medium">Delta (%)</th>
                      <th className="p-3 font-medium">Speedup</th>
                      <th className="p-3 font-medium">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#1b1d22]">
                    {recommendation.regression_details.map((reg) => (
                      <tr key={reg.query_id} className="hover:bg-white/[0.02] transition-colors">
                        <td className="p-3">
                          <span className="font-medium text-blue-300">{reg.query_id}</span>
                          <span className="text-zinc-500 block text-[11px] truncate max-w-xs">
                            {reg.query_name}
                          </span>
                        </td>
                        <td className="p-3 text-zinc-300 tabular">{reg.baseline_time_ms.toFixed(1)} ms</td>
                        <td className="p-3 text-zinc-300 tabular">{reg.candidate_time_ms.toFixed(1)} ms</td>
                        <td className="p-3 tabular">
                          <span
                            className={
                              reg.regression_percent > 10.0
                                ? "text-rose-400 font-semibold"
                                : reg.regression_percent < 0
                                ? "text-emerald-400"
                                : "text-zinc-300"
                            }
                          >
                            {reg.regression_percent > 0 ? `+${reg.regression_percent}%` : `${reg.regression_percent}%`}
                          </span>
                        </td>
                        <td className="p-3 font-semibold text-zinc-100 tabular">{reg.speedup.toFixed(2)}x</td>
                        <td className="p-3">
                          {reg.is_regressed ? (
                            <span className="text-rose-400 flex items-center gap-1 text-[11px]">
                              <XCircle className="h-3 w-3" /> Regressed
                            </span>
                          ) : (
                            <span className="text-emerald-400 flex items-center gap-1 text-[11px]">
                              <CheckCircle2 className="h-3 w-3" /> Passed
                            </span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* Rejected Candidates Table */}
          {recommendation.rejected_candidates.length > 0 && (
            <div className="rounded-lg bg-[#111215] border border-[#1b1d22] overflow-hidden">
              <div className="px-5 py-3.5 bg-[#141519] border-b border-[#1b1d22]">
                <h3 className="text-xs font-semibold text-zinc-200 flex items-center gap-2">
                  <XCircle className="h-3.5 w-3.5 text-zinc-500" />
                  Rejected Candidates &amp; Explanations
                </h3>
                <p className="text-[11px] text-zinc-500 mt-0.5">
                  Candidates that did not show measured runtime improvements, failed result equivalence,
                  or caused regressions.
                </p>
              </div>

              <div className="divide-y divide-[#1b1d22]">
                {recommendation.rejected_candidates.map((rej, i) => (
                  <div key={i} className="p-3.5 flex items-start justify-between gap-4 text-xs font-mono">
                    <div>
                      <span className="font-medium text-zinc-200">{rej.name}</span>
                      <span className="text-zinc-500 text-[10px] block">{rej.candidate_id}</span>
                    </div>
                    <div className="text-zinc-400 max-w-xl text-right text-[11px]">
                      {rej.reason}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
};
