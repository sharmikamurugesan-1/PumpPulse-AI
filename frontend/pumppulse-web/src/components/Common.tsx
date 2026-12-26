import React from "react";

export function statusPillClass(status: string): string {
  const s = (status || "").toUpperCase();
  if (["OPERATIONAL", "ACTIVE", "GOOD", "NORMAL", "COMPLETED", "RESOLVED", "OK", "LOW"].includes(s)) {
    return "pill good";
  }
  if (["WARNING", "WARN", "MEDIUM", "MODERATE", "OPEN", "ACKNOWLEDGED", "DEGRADED", "MAINTENANCE", "SCHEDULED", "HIGH"].includes(s)) {
    return "pill warn";
  }
  if (["CRITICAL", "FAULTY", "FAILED", "BAD", "ANOMALY", "OUT_OF_RANGE", "UNRELIABLE", "ERROR", "OFFLINE"].includes(s)) {
    return "pill bad";
  }
  return "pill info";
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return "—";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return value;
  return d.toLocaleString();
}

export function formatDate(value: string | null | undefined): string {
  if (!value) return "—";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return value;
  return d.toLocaleDateString();
}

export const StatusPill: React.FC<{ value: string; label?: string }> = ({ value, label }) => (
  <span className={statusPillClass(value)}>{label || value}</span>
);

export const EmptyState: React.FC<{ message: string; action?: React.ReactNode }> = ({
  message,
  action,
}) => (
  <div className="empty">
    <p style={{ margin: "0 0 10px" }}>{message}</p>
    {action}
  </div>
);

export const Modal: React.FC<{
  title: string;
  onClose: () => void;
  children: React.ReactNode;
}> = ({ title, onClose, children }) => (
  <div className="modal-backdrop" role="dialog" aria-modal="true" aria-label={title}>
    <div className="modal-card">
      <div className="card-head">
        <h3>{title}</h3>
        <button className="btn sm" type="button" onClick={onClose} aria-label="Close modal">
          ✕
        </button>
      </div>
      {children}
    </div>
  </div>
);

export const Toast: React.FC<{ message: string; isError?: boolean; onClose: () => void }> = ({
  message,
  isError,
  onClose,
}) => (
  <div className={`toast${isError ? " error" : ""}`} role="status">
    <div style={{ display: "flex", justifyContent: "space-between", gap: 12, alignItems: "center" }}>
      <span>{message}</span>
      <button
        type="button"
        onClick={onClose}
        style={{ background: "none", border: 0, color: "#fff", fontSize: 13 }}
        aria-label="Dismiss notification"
      >
        ✕
      </button>
    </div>
  </div>
);
