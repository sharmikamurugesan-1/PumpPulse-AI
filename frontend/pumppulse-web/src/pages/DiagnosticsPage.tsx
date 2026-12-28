import React, { useCallback, useEffect, useState } from "react";
import { api, extractErrorMessage } from "../api/client";
import { EmptyState, Modal, StatusPill, formatDateTime } from "../components/Common";
import { useAuth } from "../context/AuthContext";
import type { DiagnosticReport, PaginatedResponse, Sensor } from "../types";

export const DiagnosticsPage: React.FC<{
  notify: (msg: string, isError?: boolean) => void;
  onNavigate: (page: string) => void;
  refreshKey: number;
}> = ({ notify, onNavigate, refreshKey }) => {
  const { canWrite } = useAuth();
  const [reports, setReports] = useState<DiagnosticReport[]>([]);
  const [sensors, setSensors] = useState<Sensor[]>([]);
  const [selected, setSelected] = useState<DiagnosticReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [showRun, setShowRun] = useState(false);
  const [running, setRunning] = useState(false);

  const [runForm, setRunForm] = useState({
    sensor: "",
    valuesText: "",
    sampling_rate_hz: "1000",
    idempotency_key: "",
  });

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [diagRes, sRes] = await Promise.all([
        api.get<PaginatedResponse<DiagnosticReport>>("/api/v1/diagnostics/?ordering=-created_at"),
        api.get<PaginatedResponse<Sensor>>("/api/v1/sensors/"),
      ]);
      setReports(diagRes.data.results);
      setSensors(sRes.data.results);
      if (diagRes.data.results.length > 0 && !selected) {
        setSelected(diagRes.data.results[0]);
      }
      if (sRes.data.results.length > 0 && !runForm.sensor) {
        setRunForm((f) => ({
          ...f,
          sensor: String(sRes.data.results[0].id),
          sampling_rate_hz: String(sRes.data.results[0].sampling_rate_hz),
        }));
      }
    } catch (err) {
      notify(extractErrorMessage(err, "Failed to load diagnostic reports."), true);
    } finally {
      setLoading(false);
    }
  }, [notify, selected, runForm.sensor]);

  useEffect(() => {
    load();
  }, [load, refreshKey]);

  const handleRunInference = async (e: React.FormEvent) => {
    e.preventDefault();
    const rawParts = runForm.valuesText
      .split(/[\s,;]+/)
      .map((t) => t.trim())
      .filter(Boolean);
    const parsedValues: (number | null)[] = rawParts.map((t) => {
      if (t.toLowerCase() === "null" || t.toLowerCase() === "nan") return null;
      const n = Number(t);
      return Number.isFinite(n) ? n : NaN;
    });
    if (parsedValues.some((v) => v !== null && Number.isNaN(v))) {
      notify("Signal values must be comma- or space-separated numbers (or null).", true);
      return;
    }
    if (parsedValues.length < 16) {
      notify("Provide at least 16 numeric samples for DSP/FFT analysis.", true);
      return;
    }

    setRunning(true);
    try {
      const res = await api.post<{ created: boolean; diagnostic: DiagnosticReport }>(
        "/api/v1/diagnostics/run-inference/",
        {
          sensor: Number(runForm.sensor),
          values: parsedValues,
          sampling_rate_hz: Number(runForm.sampling_rate_hz) || 1000,
          idempotency_key: runForm.idempotency_key.trim() || undefined,
        }
      );
      setSelected(res.data.diagnostic);
      setShowRun(false);
      setRunForm((f) => ({ ...f, valuesText: "", idempotency_key: "" }));
      notify(
        res.data.created
          ? `AI analysis completed (${res.data.diagnostic.prediction_label}).`
          : "Returned existing diagnostic report for this idempotency key."
      );
      load();
    } catch (err) {
      notify(extractErrorMessage(err, "AI inference request failed."), true);
    } finally {
      setRunning(false);
    }
  };

  const features = selected?.features || {};
  const scalarFeatureKeys = [
    "rms",
    "peak",
    "std",
    "crest_factor",
    "skewness",
    "kurtosis",
    "dominant_frequency_hz",
    "spectral_centroid_hz",
    "spectral_energy",
  ];

  return (
    <div>
      <div className="section-head">
        <div>
          <h2>AI diagnostics</h2>
          <p>Anomaly detection, extracted DSP evidence, quality checks and uncertainty</p>
        </div>
        {canWrite && (
          <button className="btn primary" onClick={() => setShowRun(true)} disabled={sensors.length === 0}>
            Run analysis
          </button>
        )}
      </div>

      <div className="callout blue">
        Diagnosis is decision support only. Anomaly detection scores are not calibrated failure
        probabilities and never represent a technician-confirmed component fault. Always verify
        sensor quality and operating conditions before maintenance action.
      </div>

      <div className="card accent-amber" style={{ marginBottom: 16 }}>
        <div className="card-head">
          <div>
            <h3>Remaining Useful Life (RUL) Estimation</h3>
            <div className="small muted">Degradation forecasting availability &amp; data sufficiency</div>
          </div>
          <StatusPill value="WARNING" label="Insufficient data" />
        </div>
        <p className="small muted" style={{ margin: 0 }}>
          Reliable RUL predictions are currently <b>unavailable</b>. The bundled CWRU dataset
          contains seeded fault snapshots rather than labeled run-to-failure lifespans. Connect a
          run-to-failure dataset with known failure timestamps (e.g., NASA IMS Bearing or plant
          CMMS failure logs) to enable validated RUL estimation.
        </p>
      </div>

      {loading ? (
        <div className="card">
          <EmptyState message="Loading diagnostic reports..." />
        </div>
      ) : !selected ? (
        <div className="card">
          <EmptyState message="No AI diagnostic reports yet. Submit at least 16 sensor samples via 'Run analysis'." />
        </div>
      ) : (
        <>
          <div className="grid main-grid">
            <div className="card">
              <div className="card-head">
                <div>
                  <h3>Investigation · {selected.equipment_name}</h3>
                  <div className="small muted">
                    Report #{selected.id} · {formatDateTime(selected.created_at)} ·{" "}
                    {selected.sensor_name || "Sensor"}
                  </div>
                </div>
                <StatusPill
                  value={
                    selected.inference_status === "FAILED"
                      ? "FAILED"
                      : selected.prediction_label === "anomaly"
                      ? "ANOMALY"
                      : "NORMAL"
                  }
                  label={
                    selected.inference_status === "FAILED"
                      ? "Inference failed"
                      : selected.prediction_label === "anomaly"
                      ? "Possible anomaly"
                      : selected.prediction_label
                  }
                />
              </div>

              {selected.error_message && (
                <div className="callout red">{selected.error_message}</div>
              )}

              <p className="small muted">{selected.recommendation || "No recommendation recorded."}</p>

              <div className="detail">
                <span>Detection result (unsupervised)</span>
                <b>{selected.prediction_label}</b>
              </div>
              <div className="detail">
                <span>Anomaly score (not probability)</span>
                <b>{selected.anomaly_score !== null ? selected.anomaly_score : "—"}</b>
              </div>
              <div className="detail">
                <span>Uncertainty indicator</span>
                <StatusPill value={selected.uncertainty_indicator || "INFO"} />
              </div>
              <div className="detail">
                <span>Quality score</span>
                <b>
                  {selected.quality_checks?.quality_score !== undefined
                    ? `${Math.round(selected.quality_checks.quality_score * 100)} / 100 (${selected.quality_checks.quality_status || "—"})`
                    : "—"}
                </b>
              </div>
              <div className="detail">
                <span>Model / Version</span>
                <b>
                  {selected.model_name || "—"} ({selected.model_version || "—"})
                </b>
              </div>
              <div className="detail">
                <span>Explanation method</span>
                <b>
                  {selected.explanation?.method || selected.explanation_method || "—"}
                  {selected.explanation?.is_genuine_shap === false ? " (heuristic, not SHAP)" : ""}
                </b>
              </div>
              <div style={{ marginTop: 12 }}>
                <button className="btn primary sm" onClick={() => onNavigate("workorders")}>
                  Create work order →
                </button>
              </div>
            </div>

            <div className="card">
              <div className="card-head">
                <h3>Signal evidence</h3>
                <span className="small muted">Extracted DSP / FFT features</span>
              </div>
              {Object.keys(features).length === 0 ? (
                <EmptyState message="No features extracted (signal rejected or inference failed)." />
              ) : (
                scalarFeatureKeys
                  .filter((k) => typeof features[k] === "number")
                  .map((k) => (
                    <div className="detail" key={k}>
                      <span>{k.replace(/_/g, " ")}</span>
                      <b>{String(features[k])}</b>
                    </div>
                  ))
              )}
              {selected.explanation?.note && (
                <p className="small muted" style={{ marginTop: 10 }}>
                  {selected.explanation.note}
                </p>
              )}
            </div>
          </div>

          <div className="card table-card">
            <div className="card-head">
              <h3>Analysis history</h3>
              <span className="small muted">{reports.length} record(s)</span>
            </div>
            <table>
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Asset</th>
                  <th>Sensor</th>
                  <th>Result</th>
                  <th>Score</th>
                  <th>Uncertainty</th>
                  <th>Status</th>
                  <th>Time</th>
                </tr>
              </thead>
              <tbody>
                {reports.map((r) => (
                  <tr
                    key={r.id}
                    style={{
                      cursor: "pointer",
                      background: selected.id === r.id ? "#1b2b3e" : undefined,
                    }}
                    onClick={() => setSelected(r)}
                  >
                    <td>#{r.id}</td>
                    <td className="asset-name">{r.equipment_name}</td>
                    <td>{r.sensor_name || "—"}</td>
                    <td>
                      <StatusPill value={r.prediction_label} />
                    </td>
                    <td>{r.anomaly_score !== null ? r.anomaly_score : "—"}</td>
                    <td>{r.uncertainty_indicator || "—"}</td>
                    <td>
                      <StatusPill value={r.inference_status} />
                    </td>
                    <td>{formatDateTime(r.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}

      {showRun && (
        <Modal title="Run AI signal analysis (via Django → Flask)" onClose={() => setShowRun(false)}>
          <form onSubmit={handleRunInference}>
            <div className="form-field">
              <label>Sensor *</label>
              <select
                value={runForm.sensor}
                onChange={(e) => {
                  const s = sensors.find((x) => String(x.id) === e.target.value);
                  setRunForm({
                    ...runForm,
                    sensor: e.target.value,
                    sampling_rate_hz: s ? String(s.sampling_rate_hz) : runForm.sampling_rate_hz,
                  });
                }}
                required
              >
                {sensors.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name} · {s.equipment_name} ({s.sensor_type})
                  </option>
                ))}
              </select>
            </div>
            <div className="grid two-col">
              <div className="form-field">
                <label>Sampling rate (Hz)</label>
                <input
                  type="number"
                  step="any"
                  value={runForm.sampling_rate_hz}
                  onChange={(e) => setRunForm({ ...runForm, sampling_rate_hz: e.target.value })}
                  required
                />
              </div>
              <div className="form-field">
                <label>Idempotency key (optional)</label>
                <input
                  value={runForm.idempotency_key}
                  onChange={(e) => setRunForm({ ...runForm, idempotency_key: e.target.value })}
                  placeholder="e.g. batch-2026-001"
                />
              </div>
            </div>
            <div className="form-field">
              <label>Signal samples (at least 16 comma/space-separated numbers) *</label>
              <textarea
                rows={4}
                value={runForm.valuesText}
                onChange={(e) => setRunForm({ ...runForm, valuesText: e.target.value })}
                placeholder="Paste measured vibration, temperature, or current samples..."
                required
              />
            </div>
            <button className="btn primary" style={{ width: "100%" }} disabled={running}>
              {running ? "Analyzing..." : "Submit for AI analysis"}
            </button>
          </form>
        </Modal>
      )}
    </div>
  );
};
