import React, { useCallback, useEffect, useState } from "react";
import { api, extractErrorMessage } from "../api/client";
import { EmptyState, Modal, StatusPill, formatDate } from "../components/Common";
import { useAuth } from "../context/AuthContext";
import type { Equipment, PaginatedResponse, WorkOrder } from "../types";

export const WorkOrdersPage: React.FC<{
  notify: (msg: string, isError?: boolean) => void;
  refreshKey: number;
}> = ({ notify, refreshKey }) => {
  const { canWrite } = useAuth();
  const [orders, setOrders] = useState<WorkOrder[]>([]);
  const [assets, setAssets] = useState<Equipment[]>([]);
  const [tab, setTab] = useState<"all" | "open" | "progress" | "done">("all");
  const [showCreate, setShowCreate] = useState(false);
  const [completeTarget, setCompleteTarget] = useState<WorkOrder | null>(null);
  const [completionNotes, setCompletionNotes] = useState("");
  const [faultReason, setFaultReason] = useState("");
  const [componentsReplaced, setComponentsReplaced] = useState("");
  const [repairCost, setRepairCost] = useState("");
  const [downtimeStart, setDowntimeStart] = useState("");
  const [downtimeEnd, setDowntimeEnd] = useState("");
  const [verified, setVerified] = useState(false);
  const [loading, setLoading] = useState(true);

  const [form, setForm] = useState({
    equipment: "",
    title: "",
    description: "",
    priority: "MEDIUM",
    due_date: new Date(Date.now() + 3 * 86400000).toISOString().slice(0, 10),
  });

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [woRes, eqRes] = await Promise.all([
        api.get<PaginatedResponse<WorkOrder>>("/api/v1/maintenance/?ordering=due_date"),
        api.get<PaginatedResponse<Equipment>>("/api/v1/equipment/"),
      ]);
      setOrders(woRes.data.results);
      setAssets(eqRes.data.results);
      if (eqRes.data.results.length > 0 && !form.equipment) {
        setForm((f) => ({ ...f, equipment: String(eqRes.data.results[0].id) }));
      }
    } catch (err) {
      notify(extractErrorMessage(err, "Failed to load work orders."), true);
    } finally {
      setLoading(false);
    }
  }, [notify, form.equipment]);

  useEffect(() => {
    load();
  }, [load, refreshKey]);

  const filtered = orders.filter((w) => {
    if (tab === "open") return w.status === "OPEN" || w.status === "SCHEDULED";
    if (tab === "progress") return w.status === "IN_PROGRESS";
    if (tab === "done") return w.completed || w.status === "COMPLETED";
    return true;
  });

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post("/api/v1/maintenance/", {
        equipment: Number(form.equipment),
        title: form.title,
        description: form.description,
        priority: form.priority,
        due_date: form.due_date,
      });
      notify("Work order created.");
      setShowCreate(false);
      setForm((f) => ({ ...f, title: "", description: "" }));
      load();
    } catch (err) {
      notify(extractErrorMessage(err, "Could not create work order."), true);
    }
  };

  const handleStatusChange = async (wo: WorkOrder, nextStatus: string) => {
    try {
      await api.patch(`/api/v1/maintenance/${wo.id}/`, { status: nextStatus });
      notify(`Work order #${wo.id} updated to ${nextStatus}.`);
      load();
    } catch (err) {
      notify(extractErrorMessage(err, "Failed to update work order."), true);
    }
  };

  const handleComplete = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!completeTarget) return;
    try {
      await api.post(`/api/v1/maintenance/${completeTarget.id}/complete/`, {
        completion_notes: completionNotes,
        fault_reason: faultReason,
        components_replaced: componentsReplaced,
        repair_cost: repairCost || null,
        downtime_start: downtimeStart ? new Date(downtimeStart).toISOString() : null,
        downtime_end: downtimeEnd ? new Date(downtimeEnd).toISOString() : null,
        post_maintenance_verified: verified,
      });
      notify(`Work order #${completeTarget.id} completed and maintenance history updated.`);
      setCompleteTarget(null);
      setCompletionNotes("");
      setFaultReason("");
      setComponentsReplaced("");
      setRepairCost("");
      setDowntimeStart("");
      setDowntimeEnd("");
      setVerified(false);
      load();
    } catch (err) {
      notify(extractErrorMessage(err, "Failed to complete work order."), true);
    }
  };

  return (
    <div>
      <div className="section-head" style={{ marginTop: 0, marginBottom: 14 }}>
        <p style={{ margin: 0 }}>Assign, execute, track and verify maintenance activities</p>
        {canWrite && (
          <button
            className="btn primary"
            onClick={() => setShowCreate(true)}
            disabled={assets.length === 0}
          >
            ＋ Create work order
          </button>
        )}
      </div>

      <div className="tabs">
        <button className={tab === "all" ? "active" : ""} onClick={() => setTab("all")}>
          All work ({orders.length})
        </button>
        <button className={tab === "open" ? "active" : ""} onClick={() => setTab("open")}>
          Open
        </button>
        <button className={tab === "progress" ? "active" : ""} onClick={() => setTab("progress")}>
          In progress
        </button>
        <button className={tab === "done" ? "active" : ""} onClick={() => setTab("done")}>
          Completed
        </button>
      </div>

      <div className="card table-card">
        {loading ? (
          <EmptyState message="Loading work orders..." />
        ) : filtered.length === 0 ? (
          <EmptyState message="No work orders match the selected filter." />
        ) : (
          <table>
            <thead>
              <tr>
                <th>Work order</th>
                <th>Asset</th>
                <th>Task</th>
                <th>Priority</th>
                <th>Due date</th>
                <th>Status</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((wo) => (
                <tr key={wo.id}>
                  <td>WO-{wo.id}</td>
                  <td className="asset-name">{wo.equipment_name}</td>
                  <td>{wo.title}</td>
                  <td>
                    <StatusPill value={wo.priority} />
                  </td>
                  <td>{formatDate(wo.due_date)}</td>
                  <td>
                    <StatusPill value={wo.status} />
                  </td>
                  <td>
                    {canWrite && !wo.completed ? (
                      <div style={{ display: "flex", gap: 6 }}>
                        {wo.status !== "IN_PROGRESS" && (
                          <button
                            className="btn sm"
                            onClick={() => handleStatusChange(wo, "IN_PROGRESS")}
                          >
                            Start
                          </button>
                        )}
                        <button
                          className="btn sm primary"
                          onClick={() => {
                            setCompleteTarget(wo);
                            setCompletionNotes("");
                          }}
                        >
                          Complete
                        </button>
                      </div>
                    ) : (
                      <span className="small muted">
                        {wo.completed ? "Closed" : "Read-only"}
                      </span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {showCreate && (
        <Modal title="Create work order" onClose={() => setShowCreate(false)}>
          <form onSubmit={handleCreate}>
            <div className="form-field">
              <label>Asset *</label>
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
              <label>Task title *</label>
              <input
                value={form.title}
                onChange={(e) => setForm({ ...form, title: e.target.value })}
                placeholder="e.g. Inspect drive-end bearing"
                required
              />
            </div>
            <div className="form-field">
              <label>Description *</label>
              <textarea
                rows={3}
                value={form.description}
                onChange={(e) => setForm({ ...form, description: e.target.value })}
                required
              />
            </div>
            <div className="grid two-col">
              <div className="form-field">
                <label>Priority</label>
                <select
                  value={form.priority}
                  onChange={(e) => setForm({ ...form, priority: e.target.value })}
                >
                  <option value="LOW">Low</option>
                  <option value="MEDIUM">Medium</option>
                  <option value="HIGH">High</option>
                  <option value="CRITICAL">Critical</option>
                </select>
              </div>
              <div className="form-field">
                <label>Due date *</label>
                <input
                  type="date"
                  value={form.due_date}
                  onChange={(e) => setForm({ ...form, due_date: e.target.value })}
                  required
                />
              </div>
            </div>
            <button className="btn primary" style={{ width: "100%" }}>
              Create work order
            </button>
          </form>
        </Modal>
      )}

      {completeTarget && (
        <Modal
          title={`Complete WO-${completeTarget.id}`}
          onClose={() => setCompleteTarget(null)}
        >
          <form onSubmit={handleComplete}>
            <div className="form-field">
              <label>Fault / maintenance reason</label>
              <input value={faultReason} onChange={(e) => setFaultReason(e.target.value)} placeholder="e.g. Drive-end bearing wear" />
            </div>
            <div className="grid two-col">
              <div className="form-field">
                <label>Components replaced</label>
                <input value={componentsReplaced} onChange={(e) => setComponentsReplaced(e.target.value)} placeholder="e.g. 6309 Ball Bearing" />
              </div>
              <div className="form-field">
                <label>Repair cost (optional)</label>
                <input type="number" step="0.01" value={repairCost} onChange={(e) => setRepairCost(e.target.value)} />
              </div>
            </div>
            <div className="grid two-col">
              <div className="form-field">
                <label>Downtime start (recorded only)</label>
                <input type="datetime-local" value={downtimeStart} onChange={(e) => setDowntimeStart(e.target.value)} />
              </div>
              <div className="form-field">
                <label>Downtime end (recorded only)</label>
                <input type="datetime-local" value={downtimeEnd} onChange={(e) => setDowntimeEnd(e.target.value)} />
              </div>
            </div>
            <div className="form-field">
              <label>Technician findings &amp; completion notes</label>
              <textarea
                rows={3}
                value={completionNotes}
                onChange={(e) => setCompletionNotes(e.target.value)}
                placeholder="Record actual root cause, action taken, and post-repair verification."
              />
            </div>
            <label style={{ display: "flex", gap: 8, alignItems: "center", fontSize: 12, marginBottom: 14 }}>
              <input type="checkbox" checked={verified} onChange={(e) => setVerified(e.target.checked)} style={{ width: "auto" }} />
              Post-maintenance condition verified
            </label>
            <button className="btn primary" style={{ width: "100%" }}>
              Mark completed &amp; log history
            </button>
          </form>
        </Modal>
      )}
    </div>
  );
};
