import React, { useState } from "react";
import { Navbar } from "./components/Navbar";
import { Dashboard } from "./pages/Dashboard";
import { QueryAnalyzer } from "./pages/QueryAnalyzer";
import { PlanComparison } from "./pages/PlanComparison";
import { WorkloadBenchmark } from "./pages/WorkloadBenchmark";
import { Recommendations } from "./pages/Recommendations";
import { SettingsDatabase } from "./pages/SettingsDatabase";
import {
  BaselinePlanResponse,
  CandidatePlan,
  CandidateEvaluationResult,
} from "./types";

export const App: React.FC = () => {
  const [activeTab, setActiveTab] = useState<string>("dashboard");
  const [activeQuery, setActiveQuery] = useState<string>("");
  const [baselinePlan, setBaselinePlan] = useState<BaselinePlanResponse | null>(null);
  const [candidatePlans, setCandidatePlans] = useState<CandidatePlan[]>([]);
  const [evaluations, setEvaluations] = useState<CandidateEvaluationResult[]>([]);
  const [baselineMedianMs, setBaselineMedianMs] = useState<number>(0);
  const [baselineIqrMs, setBaselineIqrMs] = useState<number>(0);
  const [baselineStdDevMs, setBaselineStdDevMs] = useState<number>(0);

  const handleNavigateToAnalyzer = (sql?: string) => {
    if (sql) {
      setActiveQuery(sql);
    }
    setActiveTab("analyzer");
  };

  const handleCandidatesGenerated = (
    query: string,
    baseline: BaselinePlanResponse,
    candidates: CandidatePlan[]
  ) => {
    setActiveQuery(query);
    setBaselinePlan(baseline);
    setCandidatePlans(candidates);
    setBaselineMedianMs(baseline.execution_time_ms);
    setBaselineIqrMs(0.0);
    setBaselineStdDevMs(0.0);
    setActiveTab("comparison");
  };

  const handleNavigateToRecommendations = (
    evals: CandidateEvaluationResult[],
    baseMedianMs: number,
    baseIqrMs: number = 0.0,
    baseStdDevMs: number = 0.0
  ) => {
    setEvaluations(evals);
    setBaselineMedianMs(baseMedianMs);
    setBaselineIqrMs(baseIqrMs);
    setBaselineStdDevMs(baseStdDevMs);
    setActiveTab("recommendations");
  };

  return (
    <div className="min-h-screen bg-[#0a0b0d] text-zinc-100 flex flex-col font-sans selection:bg-brand-500/20 selection:text-brand-300">
      <Navbar activeTab={activeTab} setActiveTab={setActiveTab} />

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-8">
        {activeTab === "dashboard" && (
          <Dashboard
            onNavigateToAnalyzer={handleNavigateToAnalyzer}
            onNavigateToWorkload={() => setActiveTab("workload")}
          />
        )}

        {activeTab === "analyzer" && (
          <QueryAnalyzer
            initialQuery={activeQuery}
            onCandidatesGenerated={handleCandidatesGenerated}
          />
        )}

        {activeTab === "comparison" && (
          <PlanComparison
            query={activeQuery}
            baseline={baselinePlan}
            candidates={candidatePlans}
            onNavigateToRecommendations={handleNavigateToRecommendations}
            onNavigateToAnalyzer={() => setActiveTab("analyzer")}
          />
        )}

        {activeTab === "workload" && (
          <WorkloadBenchmark onAnalyzeQuery={handleNavigateToAnalyzer} />
        )}

        {activeTab === "recommendations" && (
          <Recommendations
            evaluations={evaluations}
            baselineMedianMs={baselineMedianMs}
            baselineIqrMs={baselineIqrMs}
            baselineStdDevMs={baselineStdDevMs}
            onNavigateToAnalyzer={() => setActiveTab("analyzer")}
          />
        )}

        {activeTab === "database" && <SettingsDatabase />}
      </main>

      {/* Refined Minimal Footer */}
      <footer className="border-t border-[#1b1d22] bg-[#0a0b0d] py-5 text-center text-xs text-zinc-500">
        <div className="max-w-7xl mx-auto px-4 flex flex-col sm:flex-row items-center justify-between gap-2">
          <span className="font-mono text-[11px] text-zinc-500">
            PostgreSQL OptiScope &bull; CS301 Database Systems &bull; IIT Ropar
          </span>
          <span className="text-[11px] text-zinc-600">
            Harsh Dalal, Dhaval Jain, Tanish Jain, Rhydam Sharma, Tanmay Gupta
          </span>
        </div>
      </footer>
    </div>
  );
};

export default App;
