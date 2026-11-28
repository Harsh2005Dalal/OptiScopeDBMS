import React, { useState, useEffect } from "react";
import {
  Layers,
  Play,
  RotateCw,
  TrendingUp,
  Clock,
  CheckCircle2,
  AlertTriangle,
  Download,
  Filter,
  ArrowRight,
} from "lucide-react";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from "recharts";
import { fetchWorkloadQueries, runWorkloadBenchmark } from "../api/client";
import { WorkloadQuery, WorkloadBenchmarkRunResult } from "../types";

interface WorkloadBenchmarkProps {
  onAnalyzeQuery: (sql: string) => void;
}

export const WorkloadBenchmark: React.FC<WorkloadBenchmarkProps> = ({
  onAnalyzeQuery,
}) => {
  const [queries, setQueries] = useState<WorkloadQuery[]>([]);
  const [running, setRunning] = useState(false);
  const [benchmarkResult, setBenchmarkResult] = useState<WorkloadBenchmarkRunResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [selectedCategory, setSelectedCategory] = useState<string>("All");

  useEffect(() => {
    fetchWorkloadQueries().then(setQueries).catch(() => {});
  }, []);

  const handleRunAll = async () => {
    setRunning(true);
    setError(null);
    try {
      const res = await runWorkloadBenchmark(undefined, 3);
      setBenchmarkResult(res);
    } catch (err: any) {
      setError(err.message || "Workload benchmark run failed.");
    } finally {
      setRunning(false);
    }
  };

  const handleExportJSON = () => {
    if (!benchmarkResult) return;
    const dataStr = "data:text/json;charset=utf-8," + encodeURIComponent(JSON.stringify(benchmarkResult, null, 2));
    const downloadAnchor = document.createElement("a");
    downloadAnchor.setAttribute("href", dataStr);
    downloadAnchor.setAttribute("download", `workload_benchmark_${benchmarkResult.benchmark_id}.json`);
    document.body.appendChild(downloadAnchor);
    downloadAnchor.click();
    downloadAnchor.remove();
  };

  const categories = ["All", ...Array.from(new Set(queries.map((q) => q.category)))];
  const filteredQueries = selectedCategory === "All"
    ? queries
    : queries.filter((q) => q.category === selectedCategory);

  // Chart data from benchmark results
  const chartData = benchmarkResult?.queries.map((q) => ({
    queryId: q.query_id,
    Baseline: q.baseline_time_ms,
    Optimized: q.optimized_time_ms,
    speedup: q.speedup,
  })) || [];

  return (
    <div className="space-y-6">
      {/* Top Banner and Suite Action */}
      <div className="rounded-lg bg-[#111215] border border-[#1b1d22] p-5 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-base font-semibold text-zinc-100">
            Workload Benchmark Suite
          </h1>
          <p className="text-xs text-zinc-400 mt-1 max-w-2xl leading-relaxed">
            A versioned test suite of 10 complex analytical queries modeling JOB-Complex characteristics
            (skewed distributions, non-key text joins, column comparisons, and deep joins).
          </p>
        </div>

        <div className="flex items-center gap-2.5">
          {benchmarkResult && (
            <button
              onClick={handleExportJSON}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded bg-zinc-800 text-zinc-300 text-xs font-medium hover:bg-zinc-700 hover:text-white transition-colors border border-zinc-700/80"
            >
              <Download className="h-3.5 w-3.5 text-zinc-400" />
              Export JSON
            </button>
          )}

          <button
            onClick={handleRunAll}
            disabled={running}
            className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded bg-blue-600 text-white text-xs font-medium hover:bg-blue-500 disabled:opacity-50 transition-colors shadow-sm"
          >
            {running ? (
              <RotateCw className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Play className="h-3.5 w-3.5" />
            )}
            Run Complete Suite (10 Queries)
          </button>
        </div>
      </div>

      {error && (
        <div className="p-3 bg-rose-950/20 border border-rose-900/40 rounded-lg text-xs text-rose-300 font-mono flex items-start gap-2">
          <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5 text-rose-400" />
          <span>{error}</span>
        </div>
      )}

      {/* Benchmark Summary Metrics Strip */}
      {benchmarkResult && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 bg-[#111215] border border-[#1b1d22] rounded-lg divide-y sm:divide-y-0 sm:divide-x divide-[#1b1d22]">
          <div className="p-4">
            <span className="text-[11px] text-zinc-500 font-mono block">Baseline Runtime</span>
            <div className="mt-1 text-lg font-semibold font-mono text-zinc-200 tabular">
              {benchmarkResult.total_baseline_ms.toFixed(1)} ms
            </div>
            <span className="text-[10px] text-zinc-500 font-mono">Default catalog plans</span>
          </div>

          <div className="p-4">
            <span className="text-[11px] text-zinc-500 font-mono block">Optimized Runtime</span>
            <div className="mt-1 text-lg font-semibold font-mono text-emerald-400 tabular">
              {benchmarkResult.total_optimized_ms.toFixed(1)} ms
            </div>
            <span className="text-[10px] text-zinc-500 font-mono">Validated candidate plans</span>
          </div>

          <div className="p-4">
            <span className="text-[11px] text-zinc-500 font-mono block">Suite Speedup</span>
            <div className="mt-1 text-lg font-semibold font-mono text-zinc-100 tabular">
              {benchmarkResult.overall_speedup.toFixed(2)}x
            </div>
            <span className="text-[10px] text-zinc-500 font-mono">Cumulative throughput</span>
          </div>

          <div className="p-4">
            <span className="text-[11px] text-zinc-500 font-mono block">Queries Improved</span>
            <div className="mt-1 text-lg font-semibold font-mono text-zinc-200 tabular">
              {benchmarkResult.queries.filter((q) => q.is_improved).length} / {benchmarkResult.total_queries}
            </div>
            <span className="text-[10px] text-zinc-500 font-mono">Verified speedup</span>
          </div>
        </div>
      )}

      {/* Chart: Baseline vs Optimized Runtime per Query */}
      {benchmarkResult && (
        <div className="rounded-lg bg-[#111215] border border-[#1b1d22] p-5">
          <h2 className="text-xs font-semibold text-zinc-200 mb-4 flex items-center gap-2">
            <TrendingUp className="h-3.5 w-3.5 text-emerald-400" />
            Query-wise Runtime Comparison: Baseline vs. Optimized (ms)
          </h2>
          <div className="h-60 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData} margin={{ top: 5, right: 20, left: 0, bottom: 5 }}>
                <XAxis dataKey="queryId" tick={{ fill: "#71717a", fontSize: 11 }} />
                <YAxis unit=" ms" tick={{ fill: "#71717a", fontSize: 11 }} />
                <Tooltip
                  contentStyle={{ backgroundColor: "#0d0e11", borderColor: "#27272a", fontSize: 12, borderRadius: 6 }}
                  formatter={(val: any, name: any) => [`${Number(val).toFixed(2)} ms`, name]}
                />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey="Baseline" fill="#3b82f6" radius={[3, 3, 0, 0]} />
                <Bar dataKey="Optimized" fill="#10b981" radius={[3, 3, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

      {/* Workload Query Catalog */}
      <div className="rounded-lg bg-[#111215] border border-[#1b1d22] overflow-hidden">
        <div className="px-5 py-3.5 bg-[#141519] border-b border-[#1b1d22] flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-xs font-semibold text-zinc-200">Workload Query Catalog</h2>
            <p className="text-[11px] text-zinc-500 mt-0.5">
              10 version-controlled queries designed to test optimizer cardinality errors and join order choices.
            </p>
          </div>

          {/* Category Filter */}
          <div className="flex items-center gap-1.5 text-xs text-zinc-400">
            <Filter className="h-3 w-3 text-zinc-500" />
            <select
              value={selectedCategory}
              onChange={(e) => setSelectedCategory(e.target.value)}
              className="bg-zinc-900 text-zinc-300 border border-zinc-700/80 rounded px-2.5 py-1 text-xs"
            >
              {categories.map((cat) => (
                <option key={cat} value={cat}>
                  {cat}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="divide-y divide-[#1b1d22]">
          {filteredQueries.map((q) => {
            const benchInfo = benchmarkResult?.queries.find((res) => res.query_id === q.id);

            return (
              <div key={q.id} className="p-4 hover:bg-white/[0.02] transition-colors">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="text-[11px] font-mono font-medium text-blue-400 bg-blue-500/10 px-2 py-0.5 rounded border border-blue-500/20">
                        {q.id}
                      </span>
                      <h3 className="text-xs font-medium text-zinc-200">{q.name}</h3>
                      <span className="text-[11px] font-mono text-zinc-500">({q.category})</span>
                    </div>
                    <p className="text-xs text-zinc-400 mt-1 max-w-2xl leading-relaxed">
                      {q.description}
                    </p>
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {q.tags.map((t) => (
                        <span key={t} className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-zinc-800 text-zinc-400">
                          #{t}
                        </span>
                      ))}
                    </div>
                  </div>

                  <div className="flex items-center gap-4">
                    {benchInfo && (
                      <div className="text-right font-mono text-xs">
                        <div className="text-zinc-400 tabular">
                          Base: <span className="text-zinc-200">{benchInfo.baseline_time_ms.toFixed(1)}ms</span> &bull; Opt:{" "}
                          <span className="text-emerald-400 font-semibold">{benchInfo.optimized_time_ms.toFixed(1)}ms</span>
                        </div>
                        <div className="text-[11px] mt-0.5 tabular">
                          Speedup:{" "}
                          <span className={benchInfo.speedup > 1.05 ? "text-emerald-400 font-semibold" : "text-zinc-400"}>
                            {benchInfo.speedup.toFixed(2)}x
                          </span>{" "}
                          <span className="text-zinc-500 font-sans">({benchInfo.recommended_candidate})</span>
                        </div>
                      </div>
                    )}

                    <button
                      onClick={() => onAnalyzeQuery(q.sql)}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded bg-zinc-800 text-zinc-300 hover:text-white hover:bg-zinc-700 transition-colors text-xs font-medium border border-zinc-700/80"
                    >
                      Analyze
                      <ArrowRight className="h-3 w-3" />
                    </button>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
};
