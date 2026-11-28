import React, { useEffect, useState } from "react";
import {
  Activity,
  Layers,
  Database,
  Sliders,
  CheckCircle2,
  AlertTriangle,
  PlayCircle,
  GitCompare,
  Sparkles,
} from "lucide-react";
import { fetchDatabaseStatus } from "../api/client";
import { DatabaseStatus } from "../types";

interface NavbarProps {
  activeTab: string;
  setActiveTab: (tab: string) => void;
}

export const Navbar: React.FC<NavbarProps> = ({ activeTab, setActiveTab }) => {
  const [dbStatus, setDbStatus] = useState<DatabaseStatus | null>(null);

  useEffect(() => {
    fetchDatabaseStatus()
      .then(setDbStatus)
      .catch(() =>
        setDbStatus({
          connected: false,
          database: "offline",
          host: "localhost",
          port: 5432,
          user: "",
          version: null,
        })
      );
    const interval = setInterval(() => {
      fetchDatabaseStatus().then(setDbStatus).catch(() => {});
    }, 15000);
    return () => clearInterval(interval);
  }, []);

  const navItems = [
    { id: "dashboard", label: "Dashboard", icon: Activity },
    { id: "analyzer", label: "Query Analyzer", icon: PlayCircle },
    { id: "comparison", label: "Plan Comparison", icon: GitCompare },
    { id: "workload", label: "Workload Benchmark", icon: Layers },
    { id: "recommendations", label: "Recommendations", icon: Sparkles },
    { id: "database", label: "Database & Settings", icon: Database },
  ];

  return (
    <header className="sticky top-0 z-50 bg-[#0a0b0d]/90 backdrop-blur-md border-b border-[#1b1d22]">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex items-center justify-between h-14">
          {/* Logo & Product Identity */}
          <div
            onClick={() => setActiveTab("dashboard")}
            className="flex items-center gap-2.5 cursor-pointer select-none group"
          >
            <div className="h-7 w-7 rounded-md bg-zinc-800 border border-zinc-700/80 flex items-center justify-center text-zinc-100 group-hover:border-zinc-500 transition-colors">
              <Sliders className="h-3.5 w-3.5 text-blue-400" />
            </div>
            <div className="flex items-center gap-2">
              <span className="text-sm font-semibold tracking-tight text-zinc-100 group-hover:text-white transition-colors">
                OptiScope
              </span>
              <span className="text-[10px] font-mono tracking-wider uppercase px-1.5 py-0.5 rounded bg-zinc-800/80 text-zinc-400 border border-zinc-700/50">
                PostgreSQL
              </span>
            </div>
          </div>

          {/* Navigation Links */}
          <nav className="hidden md:flex items-center space-x-1">
            {navItems.map((item) => {
              const Icon = item.icon;
              const isActive = activeTab === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => setActiveTab(item.id)}
                  className={`flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium transition-all ${
                    isActive
                      ? "bg-white/[0.08] text-white shadow-sm"
                      : "text-zinc-400 hover:text-zinc-200 hover:bg-white/[0.04]"
                  }`}
                >
                  <Icon
                    className={`h-3.5 w-3.5 ${
                      isActive ? "text-blue-400" : "text-zinc-400"
                    }`}
                  />
                  {item.label}
                </button>
              );
            })}
          </nav>

          {/* Database Connection Status Indicator */}
          <div className="flex items-center">
            {dbStatus?.connected ? (
              <div
                onClick={() => setActiveTab("database")}
                className="flex items-center gap-2 px-2.5 py-1 rounded-md bg-zinc-900 border border-zinc-800 hover:border-zinc-700 text-xs font-mono text-zinc-300 cursor-pointer transition-colors"
                title={`Connected to ${dbStatus.database} on port ${dbStatus.port}`}
              >
                <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
                <span className="text-zinc-200">{dbStatus.database}</span>
                <span className="text-zinc-500 text-[11px] hidden sm:inline">
                  :{dbStatus.port}
                </span>
              </div>
            ) : (
              <div
                onClick={() => setActiveTab("database")}
                className="flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-rose-950/40 border border-rose-900/60 text-xs font-mono text-rose-300 cursor-pointer"
                title="Database disconnected. Click to configure connection."
              >
                <AlertTriangle className="h-3 w-3 text-rose-400" />
                <span>Disconnected</span>
              </div>
            )}
          </div>
        </div>
      </div>
    </header>
  );
};
