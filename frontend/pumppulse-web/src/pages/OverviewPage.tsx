import React, { useCallback, useEffect, useState } from "react";
import { api, extractErrorMessage } from "../api/client";
import { EmptyState, StatusPill, formatDateTime } from "../components/Common";
import { TrendChart } from "../components/TrendChart";
import type {
  AlertItem,
  DashboardSummary,
  Equipment,
  PaginatedResponse,
  SensorReading,
} from "../types";

export const OverviewPage: React.FC<{ onNavigate: (page: string) => void; refreshKey: number }> = ({
  onNavigate,
  refreshKey,
}) => {
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [assets, setAssets] = useState<Equipment[]>([]);
  const [alerts, setAlerts] = useState<AlertItem[]>([]);
  const [readings, setReadings] = useState<SensorReading[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [sumRes, eqRes, alRes, telRes] = await Promise.all([
        api.get<DashboardSummary>("/api/v1/dashboard/summary/"),
        api.get<PaginatedResponse<Equipment>>("/api/v1/equipment/?ordering=status"),
        api.get<PaginatedResponse<AlertItem>>("/api/v1/alerts/?ordering=-created_at"),
        api.get<PaginatedResponse<SensorReading>>("/api/v1/telemetry/?ordering=recorded_at"),
      ]);
      setSummary(sumRes.data);
      setAssets(eqRes.data.results);
      setAlerts(alRes.data.results.slice(0, 5));
      setReadings(telRes.data.results.slice(-24));
    } catch (err) {
      setError(extractErrorMessage(err, "Failed to load dashboard summary."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load, refreshKey]);

  const totalAssets = summary?.equipment.total ?? 0;
  const operationalCount = summary?.equipment.by_status?.OPERATIONAL ?? 0;
  const plantScore =
    summary?.plant_health_score !== undefined && summary?.plant_health_score !== null
      ? Math.round(summary.plant_health_score)
      : totalAssets > 0
      ? Math.round((operationalCount / totalAssets) * 100)
      : 0;
  const healthPct = plantScore;

  const attentionAssets = assets.filter((a) => a.status !== "OPERATIONAL").slice(0, 5);
  const chartPoints = readings.map((r) => ({
    label: new Date(r.recorded_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
    value: r.value,
  }));

  return (
    <div>
      {error && <div className="callout red">{error}</div>}

      <div className="grid kpis">
        <div className="card">
          <div className="kpi-label">
            Monitored assets <span className="kpi-symbol">◈</span>
          </div>
          <div className="kpi-value">{loading ? "—" : totalAssets}</div>
          <div className="kpi-note">{summary?.sensors.total ?? 0} registered sensors</div>
        </div>
        <div className="card">
          <div className="kpi-label">
            Healthy assets <span className="kpi-symbol">✓</span>
          </div>
          <div className="kpi-value">
            {loading ? "—" : operationalCount}{" "}
            {totalAssets > 0 && (
              <span style={{ fontSize: 12, color: "var(--green)" }}>{healthPct}%</span>
            )}
          </div>
          <div className="kpi-note">Status: Operational</div>
        </div>
        <div className="card">
          <div className="kpi-label">
            Active alerts <span className="kpi-symbol">!</span>
          </div>
          <div className="kpi-value">{loading ? "—" : summary?.alerts.open ?? 0}</div>
          <div className="kpi-note">
            <span className="bad-text">{summary?.alerts.critical_open ?? 0} critical</span> ·{" "}
            {summary?.alerts.resolved ?? 0} resolved
          </div>
        </div>
        <div className="card">
          <div className="kpi-label">
            Open work orders <span className="kpi-symbol">☷</span>
          </div>
          <div className="kpi-value">{loading ? "—" : summary?.maintenance.open ?? 0}</div>
          <div className="kpi-note">
            {summary?.maintenance.overdue ?? 0} overdue · {summary?.maintenance.completed ?? 0}{" "}
            completed
          </div>
        </div>
      </div>

      <div className="grid main-grid">
        <div className="card">
          <div className="card-head">
            <div>
              <h3>Recent telemetry trend</h3>
              <div className="small muted">Latest recorded sensor readings from PostgreSQL</div>
            </div>
            <button className="btn sm" onClick={() => onNavigate("monitoring")}>
              Monitoring →
            </button>
          </div>
          <TrendChart
            points={chartPoints}
            stroke="#007a94"
            unit={readings[0]?.unit || ""}
            emptyMessage="No telemetry readings ingested yet. Add equipment, sensors, and readings in Condition Monitoring."
          />
        </div>

        <div className="card">
          <div className="card-head">
            <div>
              <h3>Plant health</h3>
              <div className="small muted">Asset status distribution</div>
            </div>
            <StatusPill
              value={totalAssets === 0 ? "INFO" : healthPct >= 80 ? "OPERATIONAL" : healthPct >= 50 ? "WARNING" : "CRITICAL"}
              label={totalAssets === 0 ? "No data" : healthPct >= 80 ? "Stable" : "Attention"}
            />
          </div>
          <div className="health-wrap">
            <div
              className="ring"
              style={{
                background: `conic-gradient(${healthPct >= 80 ? "var(--green)" : healthPct >= 50 ? "var(--amber)" : "var(--red)"} 0 ${healthPct}%, #293a4c ${healthPct}%)`,
              }}
            >
              <b>{totalAssets > 0 ? `${healthPct}%` : "—"}</b>
            </div>
            <div className="health-copy">
              <b>{totalAssets > 0 ? "Operational ratio" : "Awaiting assets"}</b>
              <span>
                {operationalCount} of {totalAssets} assets operational
              </span>
              <p className="small muted" style={{ margin: "6px 0 0" }}>
                {summary?.diagnostics.total ?? 0} AI diagnostic runs ({summary?.diagnostics.anomalies ?? 0} anomalies)
              </p>
            </div>
          </div>

          <div className="progress-row">
            <div className="progress-label">
              <span>Telemetry readings</span>
              <b>{summary?.telemetry.readings_total ?? 0}</b>
            </div>
            <div className="bar">
              <i style={{ width: summary && summary.telemetry.readings_total > 0 ? "100%" : "0%" }} />
            </div>
          </div>
          <div className="progress-row">
            <div className="progress-label">
              <span>Waveform batches</span>
              <b>{summary?.telemetry.batches_total ?? 0}</b>
            </div>
            <div className="bar blue">
              <i style={{ width: summary && summary.telemetry.batches_total > 0 ? "100%" : "0%" }} />
            </div>
          </div>
          <div className="progress-row">
            <div className="progress-label">
              <span>Failed inference runs</span>
              <b>{summary?.diagnostics.failed ?? 0}</b>
            </div>
            <div className="bar amber">
              <i
                style={{
                  width:
                    summary && summary.diagnostics.total > 0
                      ? `${Math.min(100, (summary.diagnostics.failed / summary.diagnostics.total) * 100)}%`
                      : "0%",
                }}
              />
            </div>
          </div>
        </div>
      </div>

      <div className="grid bottom-grid">
        <div className="card table-card">
          <div className="card-head">
            <div>
              <h3>Assets needing attention</h3>
              <div className="small muted">Non-operational equipment from asset register</div>
            </div>
            <button className="btn sm" onClick={() => onNavigate("assets")}>
              View assets →
            </button>
          </div>
          {attentionAssets.length === 0 ? (
            <EmptyState
              message={
                totalAssets === 0
                  ? "No assets registered yet."
                  : "All registered assets are currently marked Operational."
              }
            />
          ) : (
            <table>
              <thead>
                <tr>
                  <th>Asset</th>
                  <th>Location</th>
                  <th>Type</th>
                  <th>Condition</th>
                </tr>
              </thead>
              <tbody>
                {attentionAssets.map((a) => (
                  <tr key={a.id}>
                    <td>
                      <span className="asset-name">{a.name}</span>
                      <br />
                      <span className="muted">{a.serial_number || `ID-${a.id}`}</span>
                    </td>
                    <td>{a.location || "—"}</td>
                    <td>{a.equipment_type}</td>
                    <td>
                      <StatusPill value={a.status} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>

        <div className="card">
          <div className="card-head">
            <div>
              <h3>Recent events</h3>
              <div className="small muted">Latest alerts across workspace</div>
            </div>
            <button className="btn sm" onClick={() => onNavigate("alerts")}>
              View all →
            </button>
          </div>
          {alerts.length === 0 ? (
            <EmptyState message="No alerts recorded yet." />
          ) : (
            alerts.map((al) => (
              <div className="event" key={al.id}>
                <div
                  className={`event-icon${
                    al.severity === "WARNING" ? " warn" : al.resolved ? " good" : ""
                  }`}
                >
                  {al.resolved ? "✓" : "!"}
                </div>
                <div style={{ flex: 1, minWidth: 0 }}>
                  <b>
                    {al.severity} · {al.equipment_name}
                  </b>
                  <p>{al.message}</p>
                  <time>{formatDateTime(al.created_at)}</time>
                </div>
              </div>
            ))
          )}
        </div>
      </div>

      <div className="grid three-col" style={{ marginTop: 16 }}>
        <div className="card accent-dark tint-blue">
          <div className="card-head">
            <h3>Downtime summary</h3>
            <span className="pill info">Recorded only</span>
          </div>
          <div className="kpi-value" style={{ fontSize: 24 }}>
            {summary?.downtime?.total_hours ?? 0} <span className="small muted">hrs</span>
          </div>
          <div className="detail">
            <span>Planned / Unplanned</span>
            <b>
              {summary?.downtime?.planned_hours ?? 0}h / {summary?.downtime?.unplanned_hours ?? 0}h
            </b>
          </div>
          <div className="detail">
            <span>MTTR / MTBF</span>
            <b>
              {summary?.downtime?.mttr_hours ?? "—"}h / {summary?.downtime?.mtbf_hours ?? "—"}h
            </b>
          </div>
        </div>

        <div className="card accent-peacock tint-peacock">
          <div className="card-head">
            <h3>Energy consumption</h3>
            <span className="pill info">Metered kWh</span>
          </div>
          <div className="kpi-value" style={{ fontSize: 24 }}>
            {summary?.energy?.total_kwh ?? 0} <span className="small muted">kWh</span>
          </div>
          {(summary?.energy?.top_assets || []).length === 0 ? (
            <div className="small muted">No metered energy readings recorded yet.</div>
          ) : (
            (summary?.energy?.top_assets || []).slice(0, 3).map((e) => (
              <div className="detail" key={e.equipment_id}>
                <span>{e.equipment_name}</span>
                <b>{e.energy_kwh} kWh</b>
              </div>
            ))
          )}
        </div>

        <div className="card accent-light">
          <div className="card-head">
            <h3>Recent maintenance</h3>
            <button className="btn sm" onClick={() => onNavigate("maintenance")}>
              History →
            </button>
          </div>
          {(summary?.recent_maintenance || []).length === 0 ? (
            <div className="small muted">No completed maintenance records yet.</div>
          ) : (
            (summary?.recent_maintenance || []).slice(0, 3).map((m) => (
              <div className="detail" key={m.id}>
                <span>
                  {m.equipment__name} · {m.maintenance_type}
                </span>
                <b>{m.service_date}</b>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
};
