import React, { useCallback, useEffect, useState } from "react";
import { api, extractErrorMessage } from "../api/client";
import { EmptyState, Modal, StatusPill, formatDateTime } from "../components/Common";
import { useAuth } from "../context/AuthContext";
import type {
  AnalyticsReportResponse,
  DashboardSummary,
  PaginatedResponse,
  PerformanceReport,
} from "../types";

const REPORT_CATEGORIES = [
  { id: "asset_health", label: "Asset Health" },
  { id: "sensor_performance", label: "Sensor Performance" },
  { id: "anomaly_diagnostics", label: "Anomaly & Diagnostics" },
  { id: "maintenance_history", label: "Maintenance History" },
  { id: "downtime", label: "Downtime Analysis" },
  { id: "energy", label: "Energy Consumption" },
  { id: "work_orders", label: "Work Order Performance" },
];

export const ReportsPage: React.FC<{
  notify: (msg: string, isError?: boolean) => void;
  refreshKey: number;
}> = ({ notify, refreshKey }) => {
  const { canWrite } = useAuth();
  const [reports, setReports] = useState<PerformanceReport[]>([]);
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [category, setCategory] = useState("asset_health");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [analytics, setAnalytics] = useState<AnalyticsReportResponse | null>(null);
  const [showCreate, setShowCreate] = useState(false);
  const [loading, setLoading] = useState(true);
  const [form, setForm] = useState({
    title: "",
    report_type: "HEALTH_SUMMARY",
    summary: "",
  });

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const q = new URLSearchParams({ category });
      if (startDate) q.set("start", startDate);
      if (endDate) q.set("end", endDate);

      const [repRes, sumRes, anRes] = await Promise.all([
        api.get<PaginatedResponse<PerformanceReport>>("/api/v1/reports/?ordering=-created_at"),
        api.get<DashboardSummary>("/api/v1/dashboard/summary/"),
        api.get<AnalyticsReportResponse>(`/api/v1/reports/analytics/?${q.toString()}`),
      ]);
      setReports(repRes.data.results);
      setSummary(sumRes.data);
      setAnalytics(anRes.data);
    } catch (err) {
      notify(extractErrorMessage(err, "Failed to load reports."), true);
    } finally {
      setLoading(false);
    }
  }, [category, startDate, endDate, notify]);

  useEffect(() => {
    load();
  }, [load, refreshKey]);

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post("/api/v1/reports/", {
        ...form,
        period_start: startDate || null,
        period_end: endDate || null,
        metrics: analytics?.summary || summary || {},
      });
      notify("Report saved.");
      setShowCreate(false);
      setForm({ title: "", report_type: "HEALTH_SUMMARY", summary: "" });
      load();
    } catch (err) {
      notify(extractErrorMessage(err, "Could not generate report."), true);
    }
  };

  const handleExportCsv = () => {
    const rows = analytics?.rows || [];
    if (rows.length === 0) {
      notify("No rows available to export.", true);
      return;
    }
    const keys = Object.keys(rows[0]).filter((k) => typeof rows[0][k] !== "object");
    const lines = [
      keys.join(","),
      ...rows.map((r) => keys.map((k) => JSON.stringify(r[k] ?? "")).join(",")),
    ];
    const blob = new Blob([lines.join("\n")], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `pumppulse-${category}-report.csv`;
    a.click();
    URL.revokeObjectURL(url);
    notify(`Exported ${category} CSV.`);
  };

  const rows = analytics?.rows || [];
  const columns =
    rows.length > 0 ? Object.keys(rows[0]).filter((k) => typeof rows[0][k] !== "object" && k !== "methodology") : [];

  return (
    <div>
      <div className="section-head">
        <div>
          <h2>Reports &amp; analytics</h2>
          <p>7 structured industrial reports including downtime (MTBF/MTTR) and metered energy</p>
        </div>
        <div className="filters">
          <input type="date" className="control" value={startDate} onChange={(e) => setStartDate(e.target.value)} aria-label="Start date" />
          <input type="date" className="control" value={endDate} onChange={(e) => setEndDate(e.target.value)} aria-label="End date" />
          <button className="btn" onClick={handleExportCsv}>
            ⇩ Export CSV
          </button>
          <button className="btn" onClick={() => window.print()}>
            Print / PDF
          </button>
          {canWrite && (
            <button className="btn primary" onClick={() => setShowCreate(true)}>
              ＋ Save snapshot
            </button>
          )}
        </div>
      </div>

      <div className="tabs" style={{ flexWrap: "wrap" }}>
        {REPORT_CATEGORIES.map((c) => (
          <button
            key={c.id}
            type="button"
            className={category === c.id ? "active" : ""}
            onClick={() => setCategory(c.id)}
          >
            {c.label}
          </button>
        ))}
      </div>

      <div className="grid kpis">
        <div className="card accent-dark">
          <div className="kpi-label">Plant health score</div>
          <div className="kpi-value">{summary?.plant_health_score ?? "—"}</div>
          <div className="kpi-note">{summary?.equipment.total ?? 0} assets</div>
        </div>
        <div className="card accent-peacock">
          <div className="kpi-label">Recorded downtime</div>
          <div className="kpi-value">
            {summary?.downtime?.total_hours ?? 0} <span className="small muted">hrs</span>
          </div>
          <div className="kpi-note">
            MTTR: {summary?.downtime?.mttr_hours ?? "—"}h · MTBF: {summary?.downtime?.mtbf_hours ?? "—"}h
          </div>
        </div>
        <div className="card accent-light">
          <div className="kpi-label">Metered energy</div>
          <div className="kpi-value">
            {summary?.energy?.total_kwh ?? 0} <span className="small muted">kWh</span>
          </div>
          <div className="kpi-note">Actual meter readings only</div>
        </div>
        <div className="card">
          <div className="kpi-label">Completed work orders</div>
          <div className="kpi-value">{summary?.maintenance.completed ?? 0}</div>
          <div className="kpi-note">{summary?.maintenance.open ?? 0} open</div>
        </div>
      </div>

      <div className="card table-card" style={{ marginBottom: 16 }}>
        <div className="card-head">
          <h3>{REPORT_CATEGORIES.find((c) => c.id === category)?.label}</h3>
          <span className="small muted">{loading ? "Loading..." : `${rows.length} row(s)`}</span>
        </div>
        {rows.length === 0 ? (
          <EmptyState message="No records found for this report category and date range." />
        ) : (
          <table>
            <thead>
              <tr>
                {columns.map((col) => (
                  <th key={col}>{col.replace(/_/g, " ")}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((r, i) => (
                <tr key={i}>
                  {columns.map((col) => (
                    <td key={col}>{String(r[col] ?? "—")}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      <div className="card table-card">
        <div className="card-head">
          <h3>Saved report snapshots</h3>
          <span className="small muted">{reports.length} saved</span>
        </div>
        {reports.length === 0 ? (
          <EmptyState message="No saved snapshots yet." />
        ) : (
          <table>
            <thead>
              <tr>
                <th>Title</th>
                <th>Type</th>
                <th>Summary</th>
                <th>Generated</th>
              </tr>
            </thead>
            <tbody>
              {reports.map((r) => (
                <tr key={r.id}>
                  <td className="asset-name">{r.title}</td>
                  <td>
                    <StatusPill value="INFO" label={r.report_type} />
                  </td>
                  <td style={{ whiteSpace: "normal", maxWidth: 420 }}>{r.summary}</td>
                  <td>{formatDateTime(r.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {showCreate && (
        <Modal title="Save report snapshot" onClose={() => setShowCreate(false)}>
          <form onSubmit={handleGenerate}>
            <div className="form-field">
              <label>Title *</label>
              <input
                value={form.title}
                onChange={(e) => setForm({ ...form, title: e.target.value })}
                placeholder="e.g. Weekly Fleet Health Summary"
                required
              />
            </div>
            <div className="form-field">
              <label>Report type</label>
              <select
                value={form.report_type}
                onChange={(e) => setForm({ ...form, report_type: e.target.value })}
              >
                <option value="HEALTH_SUMMARY">Health Summary</option>
                <option value="ANOMALY_TREND">Anomaly Trend</option>
                <option value="MAINTENANCE_KPI">Maintenance KPI</option>
                <option value="CUSTOM">Custom</option>
              </select>
            </div>
            <div className="form-field">
              <label>Summary notes *</label>
              <textarea
                rows={3}
                value={form.summary}
                onChange={(e) => setForm({ ...form, summary: e.target.value })}
                required
              />
            </div>
            <button className="btn primary" style={{ width: "100%" }}>
              Save report snapshot
            </button>
          </form>
        </Modal>
      )}
    </div>
  );
};
