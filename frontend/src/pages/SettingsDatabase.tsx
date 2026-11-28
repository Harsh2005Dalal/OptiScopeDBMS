import React, { useState, useEffect } from "react";
import {
  Database,
  CheckCircle2,
  AlertTriangle,
  RotateCw,
  HardDrive,
  Table,
  Sliders,
  ShieldCheck,
  ChevronRight,
  Info,
} from "lucide-react";
import { fetchDatabaseStatus, fetchDatabaseTables, fetchTableDetails } from "../api/client";
import { DatabaseStatus, DatabaseTable } from "../types";

export const SettingsDatabase: React.FC = () => {
  const [dbStatus, setDbStatus] = useState<DatabaseStatus | null>(null);
  const [tables, setTables] = useState<DatabaseTable[]>([]);
  const [selectedTable, setSelectedTable] = useState<string | null>(null);
  const [tableDetails, setTableDetails] = useState<any | null>(null);
  const [loadingDetails, setLoadingDetails] = useState(false);
  const [testingConnection, setTestingConnection] = useState(false);

  // Benchmark parameters
  const [timeoutMs, setTimeoutMs] = useState(15000);
  const [warmupRuns, setWarmupRuns] = useState(5);
  const [measuredRuns, setMeasuredRuns] = useState(20);
  const [regressionThreshold, setRegressionThreshold] = useState(10.0);
  const [cachePolicy, setCachePolicy] = useState("warm");

  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
    const status = await fetchDatabaseStatus().catch(() => null);
    const tbls = await fetchDatabaseTables().catch(() => []);
    setDbStatus(status);
    setTables(tbls);
    if (tbls.length > 0 && !selectedTable) {
      handleSelectTable(tbls[0].table_name);
    }
  };

  const handleTestConnection = async () => {
    setTestingConnection(true);
    try {
      const status = await fetchDatabaseStatus();
      setDbStatus(status);
    } catch {
      setDbStatus({
        connected: false,
        database: "offline",
        host: "localhost",
        port: 5432,
        user: "postgres",
        version: null,
      });
    } finally {
      setTestingConnection(false);
    }
  };

  const handleSelectTable = async (tableName: string) => {
    setSelectedTable(tableName);
    setLoadingDetails(true);
    try {
      const details = await fetchTableDetails(tableName);
      setTableDetails(details);
    } catch {
      setTableDetails(null);
    } finally {
      setLoadingDetails(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Top Banner */}
      <div className="rounded-lg bg-[#111215] border border-[#1b1d22] p-5 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-base font-semibold text-zinc-100">
            Database &amp; Engine Configuration
          </h1>
          <p className="text-xs text-zinc-400 mt-1">
            Inspect PostgreSQL catalog tables, relation schemas, index structures, and configure benchmark parameters.
          </p>
        </div>

        <button
          onClick={handleTestConnection}
          disabled={testingConnection}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded bg-zinc-800 text-zinc-300 text-xs font-medium hover:bg-zinc-700 hover:text-white transition-colors border border-zinc-700/80"
        >
          <RotateCw className={`h-3.5 w-3.5 ${testingConnection ? "animate-spin" : ""}`} />
          Test Connection
        </button>
      </div>

      {/* Database Connection Status Strip */}
      <div className="rounded-lg bg-[#111215] border border-[#1b1d22] p-5">
        <h2 className="text-xs font-semibold text-zinc-200 mb-3 flex items-center gap-2">
          <Database className="h-3.5 w-3.5 text-zinc-400" />
          Active PostgreSQL Connection
        </h2>

        <div className="grid grid-cols-2 sm:grid-cols-4 bg-[#0d0e11] border border-[#1b1d22] rounded-md divide-y sm:divide-y-0 sm:divide-x divide-[#1b1d22] text-xs font-mono">
          <div className="p-3">
            <span className="text-zinc-500 text-[10px] block uppercase font-sans">Status</span>
            <span
              className={`font-semibold mt-1 flex items-center gap-1.5 ${
                dbStatus?.connected ? "text-emerald-400" : "text-rose-400"
              }`}
            >
              {dbStatus?.connected ? (
                <>
                  <CheckCircle2 className="h-3 w-3" /> Connected
                </>
              ) : (
                <>
                  <AlertTriangle className="h-3 w-3" /> Disconnected
                </>
              )}
            </span>
          </div>

          <div className="p-3">
            <span className="text-zinc-500 text-[10px] block uppercase font-sans">Database</span>
            <span className="text-zinc-200 font-medium mt-1 block truncate">
              {dbStatus?.database || "query_optimizer_db"}
            </span>
          </div>

          <div className="p-3">
            <span className="text-zinc-500 text-[10px] block uppercase font-sans">Host &amp; Port</span>
            <span className="text-zinc-200 font-medium mt-1 block tabular">
              {dbStatus?.host || "localhost"}:{dbStatus?.port || 5432}
            </span>
          </div>

          <div className="p-3">
            <span className="text-zinc-500 text-[10px] block uppercase font-sans">User</span>
            <span className="text-zinc-200 font-medium mt-1 block">
              {dbStatus?.user || "postgres"}
            </span>
          </div>
        </div>

        {dbStatus?.version && (
          <div className="mt-2.5 p-2 rounded bg-[#0d0e11] border border-[#1b1d22] text-[11px] text-zinc-400 font-mono truncate">
            <span className="text-zinc-500">Engine: </span>
            {dbStatus.version}
          </div>
        )}
      </div>

      {/* Benchmark Parameters Card */}
      <div className="rounded-lg bg-[#111215] border border-[#1b1d22] p-5">
        <h2 className="text-xs font-semibold text-zinc-200 mb-3 flex items-center gap-2">
          <Sliders className="h-3.5 w-3.5 text-zinc-400" />
          Benchmark &amp; Optimizer Parameters
        </h2>

        <div className="grid grid-cols-1 sm:grid-cols-5 gap-3 text-xs font-mono">
          <div>
            <label className="text-zinc-400 block mb-1 text-[11px] font-sans">Statement Timeout (ms)</label>
            <input
              type="number"
              value={timeoutMs}
              onChange={(e) => setTimeoutMs(Number(e.target.value))}
              className="w-full bg-[#0d0e11] border border-zinc-700/80 rounded px-2.5 py-1.5 text-zinc-200 focus:outline-none focus:border-zinc-500 text-xs"
            />
          </div>

          <div>
            <label className="text-zinc-400 block mb-1 text-[11px] font-sans">Warmup Runs</label>
            <input
              type="number"
              min={1}
              max={10}
              value={warmupRuns}
              onChange={(e) => setWarmupRuns(Number(e.target.value))}
              className="w-full bg-[#0d0e11] border border-zinc-700/80 rounded px-2.5 py-1.5 text-zinc-200 focus:outline-none focus:border-zinc-500 text-xs"
            />
          </div>

          <div>
            <label className="text-zinc-400 block mb-1 text-[11px] font-sans">Measured Runs</label>
            <input
              type="number"
              min={5}
              max={30}
              value={measuredRuns}
              onChange={(e) => setMeasuredRuns(Number(e.target.value))}
              className="w-full bg-[#0d0e11] border border-zinc-700/80 rounded px-2.5 py-1.5 text-zinc-200 focus:outline-none focus:border-zinc-500 text-xs"
            />
          </div>

          <div>
            <label className="text-zinc-400 block mb-1 text-[11px] font-sans">Regression Limit (%)</label>
            <input
              type="number"
              step={0.5}
              value={regressionThreshold}
              onChange={(e) => setRegressionThreshold(Number(e.target.value))}
              className="w-full bg-[#0d0e11] border border-zinc-700/80 rounded px-2.5 py-1.5 text-zinc-200 focus:outline-none focus:border-zinc-500 text-xs"
            />
          </div>

          <div>
            <label className="text-zinc-400 block mb-1 text-[11px] font-sans">Cache Policy</label>
            <select
              value={cachePolicy}
              onChange={(e) => setCachePolicy(e.target.value)}
              className="w-full bg-[#0d0e11] border border-zinc-700/80 rounded px-2.5 py-1.5 text-zinc-200 focus:outline-none focus:border-zinc-500 text-xs"
            >
              <option value="warm">Warm Cache (Standard)</option>
              <option value="cold">Cold Cache (No Pre-warm)</option>
            </select>
          </div>
        </div>
      </div>

      {/* Relational Tables and Schema Inspector */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 items-start">
        {/* Left: Table List */}
        <div className="rounded-lg bg-[#111215] border border-[#1b1d22] overflow-hidden lg:col-span-1">
          <div className="px-4 py-2.5 bg-[#141519] border-b border-[#1b1d22] flex items-center justify-between">
            <span className="text-xs font-semibold text-zinc-200">
              Workload Tables ({tables.length})
            </span>
            <span className="text-[11px] text-zinc-500 font-mono">public schema</span>
          </div>

          <div className="divide-y divide-[#1b1d22] max-h-[460px] overflow-y-auto">
            {tables.map((tbl) => (
              <div
                key={tbl.table_name}
                onClick={() => handleSelectTable(tbl.table_name)}
                className={`p-3 cursor-pointer transition-colors flex items-center justify-between ${
                  selectedTable === tbl.table_name
                    ? "bg-[#181920] border-l-2 border-blue-500 text-zinc-100"
                    : "hover:bg-white/[0.02] text-zinc-300"
                }`}
              >
                <div>
                  <div className="text-xs font-medium font-mono">{tbl.table_name}</div>
                  <div className="text-[11px] text-zinc-500 font-mono mt-0.5 tabular">
                    {tbl.estimated_row_count.toLocaleString()} rows &bull; {tbl.pretty_size}
                  </div>
                </div>
                <div className="flex items-center gap-1.5 text-zinc-500">
                  <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-zinc-800 text-zinc-400">
                    {tbl.index_count} idx
                  </span>
                  <ChevronRight className="h-3 w-3" />
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Right: Table Details Drawer */}
        <div className="rounded-lg bg-[#111215] border border-[#1b1d22] overflow-hidden lg:col-span-2 p-5">
          {tableDetails ? (
            <div className="space-y-5">
              <div>
                <h3 className="text-sm font-semibold text-zinc-100 font-mono flex items-center gap-2">
                  <Table className="h-4 w-4 text-zinc-400" />
                  {tableDetails.table_name}
                </h3>
                <span className="text-xs text-zinc-500">
                  Schema and physical index structures retrieved from PostgreSQL catalog.
                </span>
              </div>

              {/* Columns Table */}
              <div>
                <span className="text-[11px] font-medium text-zinc-300 uppercase tracking-wider block mb-2 font-mono">
                  Columns ({tableDetails.columns.length})
                </span>
                <div className="overflow-x-auto max-h-56 rounded border border-[#1b1d22]">
                  <table className="w-full text-left text-xs font-mono">
                    <thead className="bg-[#141519] text-zinc-400 border-b border-[#1b1d22] sticky top-0">
                      <tr>
                        <th className="p-2 font-medium">Name</th>
                        <th className="p-2 font-medium">Type</th>
                        <th className="p-2 font-medium">Nullable</th>
                        <th className="p-2 font-medium">Default</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#1b1d22]">
                      {tableDetails.columns.map((c: any) => (
                        <tr key={c.column_name} className="hover:bg-white/[0.02]">
                          <td className="p-2 text-zinc-200 font-medium">{c.column_name}</td>
                          <td className="p-2 text-blue-300">{c.data_type}</td>
                          <td className="p-2 text-zinc-400">{c.is_nullable}</td>
                          <td className="p-2 text-zinc-500 truncate max-w-xs">{c.column_default || "—"}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              {/* Indexes Table */}
              <div>
                <span className="text-[11px] font-medium text-zinc-300 uppercase tracking-wider block mb-2 font-mono">
                  Physical Indexes ({tableDetails.indexes.length})
                </span>
                <div className="overflow-x-auto max-h-48 rounded border border-[#1b1d22]">
                  <table className="w-full text-left text-xs font-mono">
                    <thead className="bg-[#141519] text-zinc-400 border-b border-[#1b1d22] sticky top-0">
                      <tr>
                        <th className="p-2 font-medium">Index Name</th>
                        <th className="p-2 font-medium">Column</th>
                        <th className="p-2 font-medium">Type</th>
                        <th className="p-2 font-medium">Constraint</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#1b1d22]">
                      {tableDetails.indexes.map((idx: any, i: number) => (
                        <tr key={i} className="hover:bg-white/[0.02]">
                          <td className="p-2 text-indigo-300 font-medium">{idx.index_name}</td>
                          <td className="p-2 text-zinc-200">{idx.column_name}</td>
                          <td className="p-2 text-zinc-400">{idx.access_method.toUpperCase()}</td>
                          <td className="p-2 text-zinc-500">
                            {idx.is_primary ? "PRIMARY KEY" : idx.is_unique ? "UNIQUE" : "STANDARD"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          ) : (
            <div className="p-8 text-center text-xs text-zinc-500 font-mono">
              Select a table on the left to inspect columns and indexes.
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
