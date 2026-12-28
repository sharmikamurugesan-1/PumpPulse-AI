import React, { useCallback, useEffect, useState } from "react";
import { api, extractErrorMessage } from "../api/client";
import { EmptyState, Modal, StatusPill, formatDate } from "../components/Common";
import { useAuth } from "../context/AuthContext";
import type {
  AlertItem,
  Equipment,
  MaintenanceHistoryItem,
  MaintenanceSchedule,
  PaginatedResponse,
  RecurringFailuresSummary,
  WorkOrder,
} from "../types";

export const MaintenancePage: React.FC<{
  notify: (msg: string, isError?: boolean) => void;
  onNavigate: (page: string) => void;
  refreshKey: number;
}> = ({ notify, onNavigate, refreshKey }) => {
  const { canWrite } = useAuth();
  const [schedules, setSchedules] = useState<MaintenanceSchedule[]>([]);
  const [workOrders, setWorkOrders] = useState<WorkOrder[]>([]);
  const [alerts, setAlerts] = useState<AlertItem[]>([]);
  const [assets, setAssets] = useState<Equipment[]>([]);
  const [history, setHistory] = useState<MaintenanceHistoryItem[]>([]);
  const [recurring, setRecurring] = useState<RecurringFailuresSummary | null>(null);
  const [showAdd, setShowAdd] = useState(false);
  const [form, setForm] = useState({
    equipment: "",
    title: "",
    description: "",
    frequency_days: "30",
    next_due_date: new Date().toISOString().slice(0, 10),
  });

  const load = useCallback(async () => {
    try {
      const [scRes, woRes, alRes, eqRes, hRes, rRes] = await Promise.all([
        api.get<PaginatedResponse<MaintenanceSchedule>>("/api/v1/maintenance-schedules/"),
        api.get<PaginatedResponse<WorkOrder>>("/api/v1/maintenance/"),
        api.get<PaginatedResponse<AlertItem>>("/api/v1/alerts/?resolved=false"),
        api.get<PaginatedResponse<Equipment>>("/api/v1/equipment/"),
        api.get<PaginatedResponse<MaintenanceHistoryItem>>("/api/v1/maintenance-history/"),
        api.get<RecurringFailuresSummary>("/api/v1/maintenance-history/recurring-failures/"),
      ]);
      setSchedules(scRes.data.results);
      setWorkOrders(woRes.data.results);
      setAlerts(alRes.data.results);
      setAssets(eqRes.data.results);
      setHistory(hRes.data.results);
      setRecurring(rRes.data);
      if (eqRes.data.results.length > 0 && !form.equipment) {
        setForm((f) => ({ ...f, equipment: String(eqRes.data.results[0].id) }));
      }
    } catch (err) {
      notify(extractErrorMessage(err, "Failed to load maintenance data."), true);
    }
  }, [notify, form.equipment]);

  useEffect(() => {
    load();
  }, [load, refreshKey]);

  const today = new Date().toISOString().slice(0, 10);
  const openWOs = workOrders.filter((w) => !w.completed);
  const dueToday = openWOs.filter((w) => w.due_date === today).length;
  const overdue = openWOs.filter((w) => w.due_date < today).length;

  const columns: Array<{ key: string; label: string; items: WorkOrder[] }> = [
    { key: "OPEN", label: "New / Open", items: workOrders.filter((w) => w.status === "OPEN") },
    { key: "SCHEDULED", label: "Assigned", items: workOrders.filter((w) => w.status === "SCHEDULED") },
    { key: "IN_PROGRESS", label: "In Progress", items: workOrders.filter((w) => w.status === "IN_PROGRESS") },
    { key: "COMPLETED", label: "Verified", items: workOrders.filter((w) => w.completed || w.status === "COMPLETED") },
  ];

  // Build technician activity cards from actual assigned work orders
  const techMap = new Map<string, WorkOrder[]>();
  for (const wo of workOrders) {
    const name = wo.assigned_to_username || "Unassigned Queue";
    if (!techMap.has(name)) techMap.set(name, []);
    techMap.get(name)!.push(wo);
  }
  const techCards = Array.from(techMap.entries()).slice(0, 2);

  const handleCreateSchedule = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post("/api/v1/maintenance-schedules/", {
        equipment: Number(form.equipment),
        title: form.title,
        description: form.description,
        frequency_days: Number(form.frequency_days),
        next_due_date: form.next_due_date,
      });
      notify("Preventive maintenance schedule created.");
      setShowAdd(false);
      setForm((f) => ({ ...f, title: "", description: "" }));
      load();
    } catch (err) {
      notify(extractErrorMessage(err, "Could not create schedule."), true);
    }
  };

  // Productivity SVG bars computed strictly from real work order counts
  const maxCol = Math.max(1, ...columns.map((c) => c.items.length));

  return (
    <div>
      <div className="section-head">
        <div>
          <h2>Smart Maintenance Operations</h2>
          <p>Technician activity, live work order flow and preventive schedules</p>
        </div>
        <div className="filters">
          {canWrite && (
            <button className="btn" onClick={() => setShowAdd(true)} disabled={assets.length === 0}>
              ＋ New schedule
            </button>
          )}
          <button className="btn primary" onClick={() => onNavigate("workorders")}>
            Manage work orders →
          </button>
        </div>
      </div>

      {/* Top row: Technician Activity Center (1st image) */}
      <div className="grid two-col" style={{ marginBottom: 16 }}>
        {techCards.length === 0 ? (
          <div className="card" style={{ gridColumn: "1 / -1" }}>
            <EmptyState message="No assigned maintenance work orders yet." />
          </div>
        ) : (
          techCards.map(([name, list], idx) => {
            const activeTask = list.find((w) => !w.completed) || list[0];
            const doneCount = list.filter((w) => w.completed).length;
            const pct = list.length > 0 ? Math.round((doneCount / list.length) * 100) : 0;
            return (
              <div className={`card ${idx === 0 ? "accent-peacock" : "accent-light"} tint-blue`} key={name}>
                <div className="tech-card">
                  <div className="tech-avatar">{name.slice(0, 2).toUpperCase()}</div>
                  <div style={{ flex: 1, minWidth: 0 }}>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
                      <b style={{ color: "var(--dark-blue)" }}>{name}</b>
                      <StatusPill value={activeTask.completed ? "COMPLETED" : "ACTIVE"} label={activeTask.completed ? "Available" : "On Task"} />
                    </div>
                    <div className="small muted" style={{ marginTop: 2 }}>
                      Current task: <strong style={{ color: "var(--text)" }}>{activeTask.title}</strong> ({activeTask.equipment_name})
                    </div>
                    <div className="progress-row" style={{ marginTop: 8 }}>
                      <div className="progress-label">
                        <span>{list.length} assigned order(s)</span>
                        <b>{pct}% complete</b>
                      </div>
                      <div className="bar">
                        <i style={{ width: `${Math.max(pct, 8)}%` }} />
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            );
          })
        )}
      </div>

      {/* Middle 3-column grid: Productivity | Kanban Flow | Schedules */}
      <div className="grid" style={{ gridTemplateColumns: "minmax(230px, 0.9fr) minmax(320px, 1.45fr) minmax(240px, 0.95fr)", marginBottom: 16 }}>
        <div className="card accent-dark">
          <div className="card-head">
            <h3>Productivity Analysis</h3>
            <span className="pill info">Live</span>
          </div>
          <svg viewBox="0 0 260 120" style={{ width: "100%", height: 120 }} aria-label="Work order distribution chart">
            {columns.map((c, i) => {
              const h = Math.max(12, Math.round((c.items.length / maxCol) * 84));
              const x = 18 + i * 60;
              const fill = i === 0 ? "#38a3d1" : i === 1 ? "#007a94" : i === 2 ? "#0b2540" : "#0f9d76";
              return (
                <g key={c.key}>
                  <rect x={x} y={96 - h} width={34} height={h} rx={8} fill={fill} opacity={0.92} />
                  <text x={x + 17} y={113} textAnchor="middle" fontSize="9" fill="#4c6d85">
                    {c.label.split(" ")[0]}
                  </text>
                  <text x={x + 17} y={90 - h} textAnchor="middle" fontSize="10" fontWeight="700" fill="#0b2540">
                    {c.items.length}
                  </text>
                </g>
              );
            })}
          </svg>
          <div className="detail">
            <span>Completed repairs</span>
            <b className="good-text">{columns[3].items.length}</b>
          </div>
          <div className="detail">
            <span>Active alerts</span>
            <b className="bad-text">{alerts.length}</b>
          </div>
          <div className="detail">
            <span>Overdue orders</span>
            <b className="warn-text">{overdue}</b>
          </div>
        </div>

        <div className="card">
          <div className="card-head">
            <h3>Live Work Order Flow</h3>
            <span className="small muted">{workOrders.length} total</span>
          </div>
          <div className="grid four-col" style={{ gap: 10 }}>
            {columns.map((col) => (
              <div className="kanban-col" key={col.key}>
                <div className="kanban-col-head">
                  <span>{col.label.split(" ")[0]}</span>
                  <span>{col.items.length}</span>
                </div>
                {col.items.length === 0 ? (
                  <div className="small muted" style={{ textAlign: "center", paddingTop: 18 }}>
                    None
                  </div>
                ) : (
                  col.items.slice(0, 4).map((wo) => (
                    <div
                      className="kanban-card"
                      key={wo.id}
                      onClick={() => onNavigate("workorders")}
                      style={{ cursor: "pointer" }}
                    >
                      <b style={{ color: "var(--dark-blue)" }}>WO-{wo.id}</b>
                      <div className="small muted" style={{ marginTop: 2, whiteSpace: "normal" }}>
                        {wo.equipment_name}
                      </div>
                      <div style={{ marginTop: 5 }}>
                        <StatusPill value={wo.priority} />
                      </div>
                    </div>
                  ))
                )}
              </div>
            ))}
          </div>
        </div>

        <div className="card tint-peacock">
          <div className="card-head">
            <h3>Preventive Schedules</h3>
            <span className="small muted">{schedules.length} active</span>
          </div>
          {schedules.length === 0 ? (
            <EmptyState message="No recurring schedules yet." />
          ) : (
            schedules.map((s) => (
              <div className="feature-box" key={s.id} style={{ marginBottom: 10, background: "#ffffff" }}>
                <h4>{s.title}</h4>
                <p>{s.equipment_name}</p>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginTop: 6 }}>
                  <span className="small muted">Every {s.frequency_days}d</span>
                  <span className="pill info">Due {formatDate(s.next_due_date)}</span>
                </div>
              </div>
            ))
          )}
        </div>
      </div>

      {/* Equipment Maintenance History & Recurring Failure Analysis */}
      <div className="grid bottom-grid" style={{ marginBottom: 16 }}>
        <div className="card table-card">
          <div className="card-head">
            <h3>Equipment Maintenance History</h3>
            <span className="small muted">{history.length} record(s)</span>
          </div>
          {history.length === 0 ? (
            <EmptyState message="No maintenance history recorded yet. Completing a work order automatically logs an entry." />
          ) : (
            <table>
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Asset</th>
                  <th>Type</th>
                  <th>Fault / Action</th>
                  <th>Components</th>
                </tr>
              </thead>
              <tbody>
                {history.slice(0, 10).map((h) => (
                  <tr key={h.id}>
                    <td>{formatDate(h.service_date)}</td>
                    <td className="asset-name">{h.equipment_name}</td>
                    <td>
                      <StatusPill value={h.failure_recorded ? "CRITICAL" : "INFO"} label={h.maintenance_type} />
                    </td>
                    <td style={{ whiteSpace: "normal", maxWidth: 260 }}>
                      {h.fault_category ? `${h.fault_category} — ` : ""}
                      {h.repair_action || "—"}
                    </td>
                    <td>{h.components_replaced || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>

        <div className="card accent-amber">
          <div className="card-head">
            <h3>Recurring Failure Analysis</h3>
            <span className="pill warn">{recurring?.total_failures ?? 0} failure(s)</span>
          </div>
          <div className="detail">
            <span>Total history records</span>
            <b>{recurring?.total_records ?? 0}</b>
          </div>
          {(recurring?.frequently_failing_assets || []).length > 0 && (
            <>
              <div className="small muted" style={{ fontWeight: 700, marginTop: 10 }}>
                Frequently failing assets
              </div>
              {recurring!.frequently_failing_assets.slice(0, 3).map((a) => (
                <div className="detail" key={a.equipment}>
                  <span>{a.equipment__name}</span>
                  <b className="bad-text">{a.failure_count}x</b>
                </div>
              ))}
            </>
          )}
          {(recurring?.repeated_fault_categories || []).length > 0 && (
            <>
              <div className="small muted" style={{ fontWeight: 700, marginTop: 10 }}>
                Repeated fault categories
              </div>
              {recurring!.repeated_fault_categories.slice(0, 3).map((f) => (
                <div className="detail" key={f.fault_category}>
                  <span>{f.fault_category}</span>
                  <b>{f.count}x</b>
                </div>
              ))}
            </>
          )}
          {(recurring?.total_failures ?? 0) === 0 && (
            <p className="small muted" style={{ marginTop: 10 }}>
              No recurring failures recorded yet. Close corrective work orders with a fault reason to build failure analysis trends.
            </p>
          )}
        </div>
      </div>

      {/* Bottom dark-blue telemetry status strip (1st image) */}
      <div className="bottom-strip">
        <span>Active Work Orders: <b>{openWOs.length}</b></span>
        <span>Due Today: <b>{dueToday}</b></span>
        <span>Overdue: <b>{overdue}</b></span>
        <span>Open Alerts: <b>{alerts.length}</b></span>
        <span>Schedules: <b>{schedules.length}</b></span>
        <span className="pill good" style={{ background: "rgba(45, 212, 164, 0.2)", color: "#7bf0cd" }}>
          Workflow Active
        </span>
      </div>

      {showAdd && (
        <Modal title="Create preventive schedule" onClose={() => setShowAdd(false)}>
          <form onSubmit={handleCreateSchedule}>
            <div className="form-field">
              <label>Equipment *</label>
              <select
                value={form.equipment}
                onChange={(e) => setForm({ ...form, equipment: e.target.value })}
                required
              >
                {assets.map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.name}
                  </option>
                ))}
              </select>
            </div>
            <div className="form-field">
              <label>Schedule title *</label>
              <input
                value={form.title}
                onChange={(e) => setForm({ ...form, title: e.target.value })}
                placeholder="e.g. Monthly bearing lubrication"
                required
              />
            </div>
            <div className="form-field">
              <label>Description</label>
              <textarea
                rows={2}
                value={form.description}
                onChange={(e) => setForm({ ...form, description: e.target.value })}
              />
            </div>
            <div className="grid two-col">
              <div className="form-field">
                <label>Frequency (days)</label>
                <input
                  type="number"
                  min={1}
                  value={form.frequency_days}
                  onChange={(e) => setForm({ ...form, frequency_days: e.target.value })}
                  required
                />
              </div>
              <div className="form-field">
                <label>Next due date</label>
                <input
                  type="date"
                  value={form.next_due_date}
                  onChange={(e) => setForm({ ...form, next_due_date: e.target.value })}
                  required
                />
              </div>
            </div>
            <button className="btn primary" style={{ width: "100%" }}>
              Save schedule
            </button>
          </form>
        </Modal>
      )}
    </div>
  );
};
