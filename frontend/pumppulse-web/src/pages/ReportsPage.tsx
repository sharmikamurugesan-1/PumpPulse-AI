import React, { useCallback, useEffect, useState } from "react";
import { api, extractErrorMessage } from "../api/client";
import { EmptyState, Modal, StatusPill, formatDateTime } from "../components/Common";
import { useAuth } from "../context/AuthContext";
import type { DashboardSummary, PaginatedResponse, PerformanceReport } from "../types";

export const ReportsPage: React.FC<{
  notify: (msg: string, isError?: boolean) => void;
  refreshKey: number;
}> = ({ notify, refreshKey }) => {
  const { canWrite } = useAuth();
  const [reports, setReports] = useState<PerformanceReport[]>([]);
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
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
      const [repRes, sumRes] = await Promise.all([
        api.get<PaginatedResponse<PerformanceReport>>("/api/v1/reports/?ordering=-created_at"),
        api.get<DashboardSummary>("/api/v1/dashboard/summary/"),
      ]);
      setReports(repRes.data.results);
      setSummary(sumRes.data);
    } catch (err) {
      notify(extractErrorMessage(err, "Failed to load reports."), true);
    } finally {
      setLoading(false);
    }
  }, [notify]);

  useEffect(() => {
    load();
  }, [load, refreshKey]);

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post("/api/v1/reports/", {
        ...form,
        metrics: summary || {},
      });
      notify("Report saved.");
      setShowCreate(false);
      setForm({ title: "", report_type: "HEALTH_SUMMARY", summary: "" });
      load();
    } catch (err) {
      notify(extractErrorMessage(err, "Could not generate report."), true);
    }
  };

  return (
    <div>
      <div className="section-head">
        <div>
          <h2>Reports &amp; insights</h2>
          <p>Asset condition summaries, AI diagnostic counts and maintenance KPIs</p>
        </div>
        <div className="filters">
          <button className="btn" onClick={() => window.print()}>
            ⇩ Print / PDF
          </button>
          {canWrite && (
            <button className="btn primary" onClick={() => setShowCreate(true)}>
              ＋ Save report
            </button>
          )}
        </div>
      </div>

      <div className="grid kpis">
        <div className="card">
          <div className="kpi-label">Registered assets</div>
          <div className="kpi-value">{summary?.equipment.total ?? 0}</div>
          <div className="kpi-note">{summary?.sensors.total ?? 0} sensors</div>
        </div>
        <div className="card">
          <div className="kpi-label">Diagnostic runs</div>
          <div className="kpi-value">{summary?.diagnostics.total ?? 0}</div>
          <div className="kpi-note">{summary?.diagnostics.anomalies ?? 0} anomalies flagged</div>
        </div>
        <div className="card">
          <div className="kpi-label">Completed work orders</div>
          <div className="kpi-value">{summary?.maintenance.completed ?? 0}</div>
          <div className="kpi-note">{summary?.maintenance.open ?? 0} still open</div>
        </div>
        <div className="card">
          <div className="kpi-label">Telemetry readings</div>
          <div className="kpi-value">{summary?.telemetry.readings_total ?? 0}</div>
          <div className="kpi-note">{summary?.telemetry.batches_total ?? 0} waveform batches</div>
        </div>
      </div>

      <div className="card table-card">
        <div className="card-head">
          <h3>Saved reports</h3>
          <span className="small muted">{reports.length} report(s)</span>
        </div>
        {loading ? (
          <EmptyState message="Loading reports..." />
        ) : reports.length === 0 ? (
          <EmptyState message="No reports saved yet. Click '+ Save report' to snapshot current KPIs." />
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
        <Modal title="Generate & save report" onClose={() => setShowCreate(false)}>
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
