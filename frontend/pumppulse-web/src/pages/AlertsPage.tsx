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
  const [alerts, setAlerts] = useState<AlertItem[]>([]);
  const [severity, setSeverity] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams();
      if (severity) params.set("severity", severity);
      if (statusFilter) params.set("status", statusFilter);
      params.set("ordering", "-created_at");
      const res = await api.get<PaginatedResponse<AlertItem>>(`/api/v1/alerts/?${params.toString()}`);
      setAlerts(res.data.results);
    } catch (err) {
      notify(extractErrorMessage(err, "Failed to load alerts."), true);
    } finally {
      setLoading(false);
    }
  }, [severity, statusFilter, notify]);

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

  return (
    <div>
      <div className="section-head">
        <div>
          <h2>Alerts &amp; events</h2>
          <p>Review, acknowledge and resolve equipment and AI diagnostic alerts</p>
        </div>
        <div className="filters">
          <select className="control" value={severity} onChange={(e) => setSeverity(e.target.value)}>
            <option value="">All severities</option>
            <option value="CRITICAL">Critical</option>
            <option value="WARNING">Warning</option>
            <option value="INFO">Info</option>
          </select>
          <select
            className="control"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
          >
            <option value="">All statuses</option>
            <option value="OPEN">Open</option>
            <option value="ACKNOWLEDGED">Acknowledged</option>
            <option value="RESOLVED">Resolved</option>
          </select>
        </div>
      </div>

      <div className="card">
        {loading ? (
          <EmptyState message="Loading alerts..." />
        ) : alerts.length === 0 ? (
          <EmptyState message="No alerts match the current filter." />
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
                  {al.sensor_name ? ` (${al.sensor_name})` : ""}
                </b>
                <p>{al.message}</p>
                <time>{formatDateTime(al.created_at)}</time>
              </div>
              <div style={{ display: "flex", gap: 6, alignItems: "center", flexWrap: "wrap" }}>
                <StatusPill value={al.status} />
                {canWrite && al.status === "OPEN" && (
                  <button className="btn sm" onClick={() => act(al.id, "acknowledge")}>
                    Acknowledge
                  </button>
                )}
                {canWrite && !al.resolved && (
                  <button className="btn sm primary" onClick={() => act(al.id, "resolve")}>
                    Resolve
                  </button>
                )}
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
};
