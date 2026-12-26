import React, { useEffect, useState } from "react";
import { api } from "../api/client";
import type { DiagnosticReport, Equipment, PaginatedResponse } from "../types";

/**
 * Compatibility wrapper preserving the legacy Dashboard export using the
 * unified API client and current backend DiagnosticReport schema.
 */
export const Dashboard: React.FC = () => {
  const [machinery, setMachinery] = useState<Equipment[]>([]);
  const [activeReport, setActiveReport] = useState<DiagnosticReport | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([
      api.get<PaginatedResponse<Equipment>>("/api/v1/equipment/"),
      api.get<PaginatedResponse<DiagnosticReport>>("/api/v1/diagnostics/?ordering=-created_at"),
    ])
      .then(([eqRes, diagRes]) => {
        setMachinery(eqRes.data.results);
        setActiveReport(diagRes.data.results[0] || null);
      })
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <div>Loading telemetry...</div>;

  return (
    <div className="dashboard-container">
      <h2>PumpPulse AI — Fleet Telemetry</h2>
      <div className="grid two-col">
        <div className="card">
          <h3>Industrial Machinery Units</h3>
          {machinery.length === 0 ? (
            <div className="empty">No assets registered yet.</div>
          ) : (
            <ul>
              {machinery.map((item) => (
                <li key={item.id}>
                  <strong>{item.name}</strong> — {item.status}
                </li>
              ))}
            </ul>
          )}
        </div>
        {activeReport && (
          <div className="card">
            <h3>Latest AI Diagnostic</h3>
            <p>Anomaly Score: {activeReport.anomaly_score ?? "—"}</p>
            <p>Uncertainty: {activeReport.uncertainty_indicator || "—"}</p>
            <p>Recommendation: {activeReport.recommendation || "—"}</p>
          </div>
        )}
      </div>
    </div>
  );
};
