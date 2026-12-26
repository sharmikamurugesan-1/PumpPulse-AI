import React, { useCallback, useEffect, useState } from "react";
import { api, extractErrorMessage } from "../api/client";
import { EmptyState, Modal, StatusPill, formatDate } from "../components/Common";
import { useAuth } from "../context/AuthContext";
import type {
  AlertItem,
  Equipment,
  MaintenanceSchedule,
  PaginatedResponse,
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
      const [scRes, woRes, alRes, eqRes] = await Promise.all([
        api.get<PaginatedResponse<MaintenanceSchedule>>("/api/v1/maintenance-schedules/"),
        api.get<PaginatedResponse<WorkOrder>>("/api/v1/maintenance/"),
        api.get<PaginatedResponse<AlertItem>>("/api/v1/alerts/?resolved=false"),
        api.get<PaginatedResponse<Equipment>>("/api/v1/equipment/"),
      ]);
      setSchedules(scRes.data.results);
      setWorkOrders(woRes.data.results);
      setAlerts(alRes.data.results);
      setAssets(eqRes.data.results);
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

  return (
    <div>
      <div className="section-head">
        <div>
          <h2>Maintenance intelligence</h2>
          <p>Prioritize inspections using active alerts, overdue work orders and preventive schedules</p>
        </div>
        <div className="filters">
          {canWrite && (
            <button className="btn" onClick={() => setShowAdd(true)} disabled={assets.length === 0}>
              ＋ New schedule
            </button>
          )}
          <button className="btn primary" onClick={() => onNavigate("workorders")}>
            Open work orders →
          </button>
        </div>
      </div>

      <div className="grid kpis">
        <div className="card">
          <div className="kpi-label">Active alerts</div>
          <div className="kpi-value">{alerts.length}</div>
          <div className="kpi-note">Require triage</div>
        </div>
        <div className="card">
          <div className="kpi-label">Open work orders</div>
          <div className="kpi-value">{openWOs.length}</div>
          <div className="kpi-note">Pending execution</div>
        </div>
        <div className="card">
          <div className="kpi-label">Due today</div>
          <div className="kpi-value">{dueToday}</div>
          <div className="kpi-note warn-text">Schedule confirmation</div>
        </div>
        <div className="card">
          <div className="kpi-label">Overdue</div>
          <div className="kpi-value">{overdue}</div>
          <div className="kpi-note bad-text">Past due date</div>
        </div>
      </div>

      <div className="card table-card" style={{ marginBottom: 14 }}>
        <div className="card-head">
          <div>
            <h3>Priority queue</h3>
            <div className="small muted">Open work orders ordered by due date</div>
          </div>
        </div>
        {openWOs.length === 0 ? (
          <EmptyState message="No open maintenance work orders." />
        ) : (
          <table>
            <thead>
              <tr>
                <th>Priority</th>
                <th>Asset</th>
                <th>Task</th>
                <th>Due date</th>
                <th>Status</th>
                <th>Assigned to</th>
              </tr>
            </thead>
            <tbody>
              {openWOs.map((w) => (
                <tr key={w.id}>
                  <td>
                    <StatusPill value={w.priority} />
                  </td>
                  <td className="asset-name">{w.equipment_name}</td>
                  <td>{w.title}</td>
                  <td>{formatDate(w.due_date)}</td>
                  <td>
                    <StatusPill value={w.status} />
                  </td>
                  <td>{w.assigned_to_username || "Unassigned"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      <div className="card table-card">
        <div className="card-head">
          <div>
            <h3>Preventive maintenance schedules</h3>
            <div className="small muted">Recurring inspection plans</div>
          </div>
        </div>
        {schedules.length === 0 ? (
          <EmptyState message="No preventive maintenance schedules configured yet." />
        ) : (
          <table>
            <thead>
              <tr>
                <th>Schedule</th>
                <th>Asset</th>
                <th>Frequency</th>
                <th>Next due</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {schedules.map((s) => (
                <tr key={s.id}>
                  <td className="asset-name">{s.title}</td>
                  <td>{s.equipment_name}</td>
                  <td>Every {s.frequency_days} days</td>
                  <td>{formatDate(s.next_due_date)}</td>
                  <td>
                    <StatusPill value={s.is_active ? "ACTIVE" : "INACTIVE"} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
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
