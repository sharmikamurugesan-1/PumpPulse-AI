import React, { useCallback, useEffect, useState } from "react";
import { api, extractErrorMessage } from "../api/client";
import { EmptyState, StatusPill, formatDateTime } from "../components/Common";
import { useAuth } from "../context/AuthContext";
import type { AlertItem, PaginatedResponse } from "../types";

export const AlertsPage: React.FC<{
  notify: (msg: string, isError?: boolean) => void;
  refreshKey: number;
}> = ({ notify, refreshKey }) => {
  const { canWrite } = useAuth();
  const [allAlerts, setAllAlerts] = useState<AlertItem[]>([]);
  const [severity, setSeverity] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await api.get<PaginatedResponse<AlertItem>>("/api/v1/alerts/?ordering=-created_at");
      setAllAlerts(res.data.results);
    } catch (err) {
      notify(extractErrorMessage(err, "Failed to load alerts."), true);
    } finally {
      setLoading(false);
    }
  }, [notify]);

  useEffect(() => {
    load();
  }, [load, refreshKey]);

  const act = async (id: number, action: "acknowledge" | "resolve") => {
    try {
      await api.post(`/api/v1/alerts/${id}/${action}/`);
      notify(`Alert #${id} ${action === "acknowledge" ? "acknowledged" : "resolved"}.`);
      load();
    } catch (err) {
      notify(extractErrorMessage(err, `Failed to ${action} alert.`), true);
    }
  };

  const criticalCount = allAlerts.filter((a) => a.severity === "CRITICAL" && !a.resolved).length;
  const warningCount = allAlerts.filter((a) => a.severity === "WARNING" && !a.resolved).length;
  const infoCount = allAlerts.filter((a) => a.severity === "INFO" && !a.resolved).length;

  const filtered = allAlerts.filter((a) => {
    if (severity && a.severity !== severity) return false;
    if (statusFilter && a.status !== statusFilter) return false;
    return true;
  });

  return (
    <div>
      <div className="section-head">
        <div>
          <h2>Alarms &amp; Events</h2>
          <p>Live overview of active alarms, acknowledgements and recent events</p>
        </div>
      </div>

      {/* Top 3 accented KPI cards (3rd reference image) */}
      <div className="grid three-col" style={{ marginBottom: 16 }}>
        <div className="card accent-red">
          <div className="kpi-label">CRITICAL</div>
          <div className="kpi-value">{criticalCount}</div>
          <div className="kpi-note bad-text">{criticalCount} active</div>
        </div>
        <div className="card accent-amber">
          <div className="kpi-label">WARNING / MAJOR</div>
          <div className="kpi-value">{warningCount}</div>
          <div className="kpi-note warn-text">{warningCount} active</div>
        </div>
        <div className="card accent-light">
          <div className="kpi-label">INFO / MINOR</div>
          <div className="kpi-value">{infoCount}</div>
          <div className="kpi-note">{infoCount} active</div>
        </div>
      </div>

      {/* Main 2-column layout: Active Alarms Table | Event Timeline (3rd image) */}
      <div className="grid main-grid">
        <div className="card table-card">
          <div className="card-head" style={{ flexWrap: "wrap", alignItems: "flex-start" }}>
            <div>
              <h3>Active Alarms</h3>
              <div style={{ fontSize: 15, fontWeight: 750, color: "var(--peacock)", marginTop: 2 }}>
                All current alarms sorted by priority.
              </div>
            </div>
            <div style={{ display: "flex", flexDirection: "column", gap: 6, alignItems: "flex-end" }}>
              <div className="tabs" style={{ marginBottom: 0 }}>
                {["", "CRITICAL", "WARNING", "INFO"].map((val) => (
                  <button
                    key={val || "ALL"}
                    type="button"
                    className={severity === val ? "active" : ""}
                    onClick={() => setSeverity(val)}
                  >
                    {val === "" ? "All" : val === "CRITICAL" ? "Critical" : val === "WARNING" ? "Warning" : "Info"}
                  </button>
                ))}
              </div>
              <div className="tabs" style={{ marginBottom: 0 }}>
                {["", "OPEN", "ACKNOWLEDGED", "RESOLVED"].map((val) => (
                  <button
                    key={val || "ALL_S"}
                    type="button"
                    className={statusFilter === val ? "active" : ""}
                    onClick={() => setStatusFilter(val)}
                  >
                    {val === "" ? "All status" : val === "OPEN" ? "Active" : val === "ACKNOWLEDGED" ? "Acked" : "Cleared"}
                  </button>
                ))}
              </div>
            </div>
          </div>

          {loading ? (
            <EmptyState message="Loading alarms..." />
          ) : filtered.length === 0 ? (
            <EmptyState message="No alarms match the selected filters." />
          ) : (
            <table>
              <thead>
                <tr>
                  <th>Priority</th>
                  <th>Asset</th>
                  <th>Message</th>
                  <th>Status</th>
                  <th>Time</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((al) => (
                  <tr key={al.id}>
                    <td>
                      <StatusPill value={al.severity} />
                    </td>
                    <td className="asset-name">
                      {al.equipment_name}
                      {al.sensor_name ? <div className="small muted">{al.sensor_name}</div> : null}
                    </td>
                    <td style={{ whiteSpace: "normal", maxWidth: 280 }}>{al.message}</td>
                    <td>
                      <StatusPill value={al.status} />
                    </td>
                    <td className="small muted">{formatDateTime(al.created_at)}</td>
                    <td>
                      {canWrite && !al.resolved ? (
                        <div style={{ display: "flex", gap: 6 }}>
                          {al.status === "OPEN" && (
                            <button className="btn sm" onClick={() => act(al.id, "acknowledge")}>
                              Ack
                            </button>
                          )}
                          <button className="btn sm primary" onClick={() => act(al.id, "resolve")}>
                            Resolve
                          </button>
                        </div>
                      ) : (
                        <span className="small muted">{al.resolved ? "Cleared" : "Read-only"}</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>

        <div className="card tint-blue">
          <div className="card-head">
            <div>
              <h3>Event Timeline</h3>
              <div style={{ fontSize: 15, fontWeight: 750, color: "var(--dark-blue)", marginTop: 2 }}>
                Latest significant actions.
              </div>
            </div>
          </div>
          {allAlerts.length === 0 ? (
            <EmptyState message="No events logged yet." />
          ) : (
            allAlerts.slice(0, 8).map((ev) => {
              const cls = ev.severity === "CRITICAL" ? "critical" : ev.severity === "WARNING" ? "warning" : "info";
              return (
                <div className={`alert-timeline-item ${cls}`} key={ev.id}>
                  <div className="small muted" style={{ minWidth: 42, fontWeight: 600 }}>
                    {new Date(ev.created_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
                  </div>
                  <div style={{ minWidth: 0 }}>
                    <b style={{ fontSize: 12, color: "var(--dark-blue)" }}>
                      {ev.severity} · {ev.equipment_name}
                    </b>
                    <div className="small muted" style={{ marginTop: 2 }}>
                      {ev.message}
                    </div>
                  </div>
                </div>
              );
            })
          )}
        </div>
      </div>
    </div>
  );
};
