import React, { useEffect, useState } from "react";
import {
  Activity,
  Layers,
  Zap,
  ShieldCheck,
  Database,
  ArrowRight,
  BookOpen,
  Terminal,
  Cpu,
  BarChart2,
} from "lucide-react";
import { fetchDatabaseStatus, fetchDatabaseTables, fetchWorkloadQueries } from "../api/client";
import { DatabaseStatus, DatabaseTable, WorkloadQuery } from "../types";

interface DashboardProps {
  onNavigateToAnalyzer: (querySql?: string) => void;
  onNavigateToWorkload: () => void;
}

export const Dashboard: React.FC<DashboardProps> = ({
  onNavigateToAnalyzer,
  onNavigateToWorkload,
}) => {
  const [dbStatus, setDbStatus] = useState<DatabaseStatus | null>(null);
  const [tables, setTables] = useState<DatabaseTable[]>([]);
  const [workloadQueries, setWorkloadQueries] = useState<WorkloadQuery[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([
      fetchDatabaseStatus().catch(() => null),
      fetchDatabaseTables().catch(() => []),
      fetchWorkloadQueries().catch(() => []),
    ]).then(([status, tbls, queries]) => {
      setDbStatus(status);
      setTables(tbls);
      setWorkloadQueries(queries);
      setLoading(false);
    });
  }, []);

  const totalTuples = tables.reduce((acc, t) => acc + (t.estimated_row_count || 0), 0);

  return (
    <div className="space-y-8">
      {/* Page Header */}
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 pb-6 border-b border-[#1b1d22]">
        <div>
          <div className="flex items-center gap-2 mb-2">
            <span className="text-[11px] font-mono uppercase tracking-wider text-zinc-500">
              DBMS Project &bull; CS301 IIT Ropar
            </span>
          </div>
          <h1 className="text-2xl sm:text-3xl font-semibold tracking-tight text-zinc-100">
            PostgreSQL Query Optimizer &amp; Plan Visualizer
          </h1>
          <p className="mt-1.5 text-sm text-zinc-400 max-w-2xl leading-relaxed">
            Evidence-based query optimization. Inspect execution-plan trees, isolate operator Q-errors,
            evaluate transaction-local planner candidate variations, and benchmark regressions under controlled conditions.
          </p>
        </div>

        <div className="flex items-center gap-2.5 shrink-0">
          <button
            onClick={() => onNavigateToAnalyzer()}
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-md bg-blue-600 text-white text-xs font-medium hover:bg-blue-500 transition-colors shadow-sm"
          >
            <Terminal className="h-3.5 w-3.5" />
            Open Query Analyzer
          </button>
          <button
            onClick={onNavigateToWorkload}
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-md bg-zinc-900 text-zinc-300 text-xs font-medium hover:bg-zinc-800 hover:text-white transition-colors border border-zinc-800"
          >
            <Layers className="h-3.5 w-3.5 text-zinc-400" />
            Benchmark Suite
          </button>
        </div>
      </div>

      {/* Unified Overview Metrics Strip */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 bg-[#111215] border border-[#1b1d22] rounded-lg divide-y sm:divide-y-0 sm:divide-x divide-[#1b1d22]">
        {/* Metric 1: Database Status */}
        <div className="p-5">
          <div className="flex items-center justify-between text-zinc-400 text-xs">
            <span className="font-medium">Database Engine</span>
            <Database className="h-3.5 w-3.5 text-zinc-500" />
          </div>
          <div className="mt-3 flex items-baseline gap-2">
            <span className="text-xl font-semibold tracking-tight text-zinc-100">
              {dbStatus?.connected ? "PostgreSQL 18" : "Disconnected"}
            </span>
            {dbStatus?.connected && (
              <span className="inline-flex items-center gap-1 text-[11px] text-emerald-400 font-medium">
                <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
                Active
              </span>
            )}
          </div>
          <p className="mt-1 text-xs text-zinc-500 font-mono truncate">
            {dbStatus?.database ? `${dbStatus.database} on port ${dbStatus.port}` : "No connection"}
          </p>
        </div>

        {/* Metric 2: Benchmark Workload */}
        <div className="p-5">
          <div className="flex items-center justify-between text-zinc-400 text-xs">
            <span className="font-medium">Workload Suite</span>
            <Layers className="h-3.5 w-3.5 text-zinc-500" />
          </div>
          <div className="mt-3 flex items-baseline gap-2">
            <span className="text-xl font-semibold tracking-tight text-zinc-100 tabular">
              {workloadQueries.length}
            </span>
            <span className="text-xs text-zinc-500">Benchmark Queries</span>
          </div>
          <p className="mt-1 text-xs text-zinc-500">
            JOB-Complex join structures &amp; filters
          </p>
        </div>

        {/* Metric 3: Database Volume */}
        <div className="p-5">
          <div className="flex items-center justify-between text-zinc-400 text-xs">
            <span className="font-medium">Seeded Corpus</span>
            <Activity className="h-3.5 w-3.5 text-zinc-500" />
          </div>
          <div className="mt-3 flex items-baseline gap-2">
            <span className="text-xl font-semibold tracking-tight text-zinc-100 tabular">
              {totalTuples.toLocaleString()}
            </span>
            <span className="text-xs text-zinc-500">tuples</span>
          </div>
          <p className="mt-1 text-xs text-zinc-500">
            {tables.length} indexed relational tables
          </p>
        </div>

        {/* Metric 4: Diagnostic Engine */}
        <div className="p-5">
          <div className="flex items-center justify-between text-zinc-400 text-xs">
            <span className="font-medium">Diagnostic Rules</span>
            <ShieldCheck className="h-3.5 w-3.5 text-zinc-500" />
          </div>
          <div className="mt-3 flex items-baseline gap-2">
            <span className="text-xl font-semibold tracking-tight text-zinc-100">
              6 Rules
            </span>
            <span className="text-xs text-zinc-400 font-mono">Q &gt; 1.0</span>
          </div>
          <p className="mt-1 text-xs text-zinc-500">
            Q-error, early termination &amp; disk spills
          </p>
        </div>
      </div>

      {/* Benchmark Workload Showcase */}
      <div>
        <div className="flex items-center justify-between mb-4">
          <div>
            <h2 className="text-sm font-semibold tracking-tight text-zinc-100">
              Standard Benchmark Queries
            </h2>
            <p className="text-xs text-zinc-400 mt-0.5">
              Select any query to inspect its baseline plan tree, Q-errors, and test candidate variations.
            </p>
          </div>
          <button
            onClick={onNavigateToWorkload}
            className="text-xs text-zinc-400 hover:text-zinc-200 transition-colors flex items-center gap-1"
          >
            View all queries <ArrowRight className="h-3 w-3" />
          </button>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
          {workloadQueries.slice(0, 6).map((q) => (
            <div
              key={q.id}
              onClick={() => onNavigateToAnalyzer(q.sql)}
              className="p-4 rounded-lg bg-[#111215] border border-[#1b1d22] hover:border-zinc-700 hover:bg-[#141519] cursor-pointer transition-all flex flex-col justify-between group"
            >
              <div>
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[11px] font-mono font-medium text-blue-400 bg-blue-500/10 px-2 py-0.5 rounded border border-blue-500/20">
                    {q.id}
                  </span>
                  <span className="text-[11px] text-zinc-500 font-mono">{q.category}</span>
                </div>
                <h3 className="text-xs font-medium text-zinc-200 mt-2.5 group-hover:text-white transition-colors">
                  {q.name}
                </h3>
                <p className="text-xs text-zinc-500 mt-1 line-clamp-2 leading-relaxed">
                  {q.description}
                </p>
              </div>

              <div className="mt-3 pt-3 border-t border-[#1b1d22] flex items-center justify-between">
                <div className="flex flex-wrap gap-1">
                  {q.tags.slice(0, 2).map((tag) => (
                    <span
                      key={tag}
                      className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-zinc-800/80 text-zinc-400"
                    >
                      {tag}
                    </span>
                  ))}
                </div>
                <span className="text-[11px] text-zinc-500 group-hover:text-blue-400 flex items-center gap-1 transition-colors">
                  Analyze <ArrowRight className="h-3 w-3" />
                </span>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Research Methodology & Theoretical Grounding */}
      <div className="rounded-lg bg-[#111215] border border-[#1b1d22] p-6">
        <div className="flex items-center gap-2 mb-4">
          <BookOpen className="h-4 w-4 text-zinc-400" />
          <h2 className="text-sm font-semibold tracking-tight text-zinc-100">
            Academic Research Grounding
          </h2>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-6 text-xs text-zinc-400 leading-relaxed">
          <div>
            <div className="font-medium text-zinc-200 mb-1.5">
              Still Asking: How Good Are Query Optimizers, Really? (PVLDB 2025)
            </div>
            <p>
              Cardinality estimation errors compound exponentially across joins. Q-error isolates
              misestimates per operator. High Q-error indicates where PostgreSQL's cost model is misinformed.
            </p>
          </div>
          <div>
            <div className="font-medium text-zinc-200 mb-1.5">
              OptMark: Optimizer Benchmarking (Li et al., 2016)
            </div>
            <p>
              Differentiates optimizer search effort from resulting execution plan quality.
              Evaluates candidates using controlled repetitions and result equivalence checks.
            </p>
          </div>
          <div>
            <div className="font-medium text-zinc-200 mb-1.5">
              JOB-Complex Benchmark (VLDB AIDB 2025)
            </div>
            <p>
              Replicates non-uniform distributions, non-key text correlations, and deep join graphs
              where standard single-column statistics and independence assumptions break down.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
};
