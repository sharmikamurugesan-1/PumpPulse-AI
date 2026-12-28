import React, { useCallback, useEffect, useState } from "react";
import { api, extractErrorMessage } from "../api/client";
import { EmptyState, Modal, StatusPill, formatDateTime } from "../components/Common";
import { TrendChart } from "../components/TrendChart";
import { useAuth } from "../context/AuthContext";
import type { PaginatedResponse, Sensor, SensorReading } from "../types";

const RadialGauge: React.FC<{ label: string; value: number; max: number; unit: string; color: string }> = ({
  label,
  value,
  max,
  unit,
  color,
}) => {
  const pct = max > 0 ? Math.min(100, Math.max(0, (value / max) * 100)) : 0;
  return (
    <div className="card" style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 8 }}>
      <div className="small muted" style={{ fontWeight: 700, letterSpacing: "0.7px", textTransform: "uppercase" }}>
        {label}
      </div>
      <div
        className="ring"
        style={{
          width: 96,
          height: 96,
          background: `conic-gradient(${color} 0 ${pct}%, #e0eff6 ${pct}%)`,
        }}
      >
        <b style={{ fontSize: 18 }}>
          {value.toFixed(1)}
        </b>
      </div>
      <div className="small muted">{unit}</div>
    </div>
  );
};

export const MonitoringPage: React.FC<{
  notify: (msg: string, isError?: boolean) => void;
  refreshKey: number;
}> = ({ notify, refreshKey }) => {
  const { canWrite } = useAuth();
  const [sensors, setSensors] = useState<Sensor[]>([]);
  const [selectedSensorId, setSelectedSensorId] = useState<string>("");
  const [readings, setReadings] = useState<SensorReading[]>([]);
  const [loading, setLoading] = useState(true);
  const [showThresholds, setShowThresholds] = useState(true);
  const [showIngest, setShowIngest] = useState(false);
  const [readingValue, setReadingValue] = useState("");

  const loadSensors = useCallback(async () => {
    try {
      const res = await api.get<PaginatedResponse<Sensor>>("/api/v1/sensors/");
      setSensors(res.data.results);
      if (res.data.results.length > 0 && !selectedSensorId) {
        setSelectedSensorId(String(res.data.results[0].id));
      }
    } catch (err) {
      notify(extractErrorMessage(err, "Failed to load sensors."), true);
    }
  }, [notify, selectedSensorId]);

  const loadReadings = useCallback(async () => {
    setLoading(true);
    try {
      const q = selectedSensorId
        ? `?sensor=${selectedSensorId}&ordering=recorded_at`
        : "?ordering=recorded_at";
      const res = await api.get<PaginatedResponse<SensorReading>>(`/api/v1/telemetry/${q}`);
      setReadings(res.data.results);
    } catch (err) {
      notify(extractErrorMessage(err, "Failed to load telemetry readings."), true);
    } finally {
      setLoading(false);
    }
  }, [selectedSensorId, notify]);

  useEffect(() => {
    loadSensors();
  }, [loadSensors, refreshKey]);

  useEffect(() => {
    loadReadings();
  }, [loadReadings, refreshKey]);

  const selectedSensor = sensors.find((s) => String(s.id) === selectedSensorId) || null;
  const goodCount = readings.filter((r) => r.quality_status === "GOOD").length;
  const qualityPct = readings.length > 0 ? Math.round((goodCount / readings.length) * 100) : 0;
  const latest = readings.length > 0 ? readings[readings.length - 1] : null;
  const vals = readings.map((r) => r.value);
  const minVal = vals.length ? Math.min(...vals) : 0;
  const maxVal = vals.length ? Math.max(...vals) : 0;
  const avgVal = vals.length ? vals.reduce((a, b) => a + b, 0) / vals.length : 0;
  const deltaVal = maxVal - minVal;

  const handleIngest = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedSensorId) return;
    try {
      await api.post("/api/v1/telemetry/", {
        sensor: Number(selectedSensorId),
        value: Number(readingValue),
      });
      notify("Telemetry reading ingested.");
      setReadingValue("");
      setShowIngest(false);
      loadReadings();
    } catch (err) {
      notify(extractErrorMessage(err, "Failed to ingest reading."), true);
    }
  };

  const chartPoints = readings.slice(-40).map((r) => ({
    label: new Date(r.recorded_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
    value: r.value,
  }));

  const gaugeMax = Math.max(selectedSensor?.max_threshold || 0, maxVal * 1.15, 10);

  return (
    <div>
      {/* Top 2-column Unit View header (2nd reference image) */}
      <div className="grid main-grid" style={{ marginBottom: 16 }}>
        <div className="card accent-peacock tint-blue">
          <div className="card-head" style={{ flexWrap: "wrap" }}>
            <div>
              <div className="crumb">Selected Unit</div>
              <h2 style={{ margin: "2px 0 0", fontSize: 19, color: "var(--dark-blue)" }}>
                {selectedSensor ? `${selectedSensor.equipment_name} — ${selectedSensor.name}` : "All Registered Sensors"}
              </h2>
            </div>
            <div className="filters">
              <select
                className="control"
                value={selectedSensorId}
                onChange={(e) => setSelectedSensorId(e.target.value)}
              >
                <option value="">All sensors</option>
                {sensors.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name} · {s.equipment_name}
                  </option>
                ))}
              </select>
              {canWrite && (
                <button
                  className="btn primary sm"
                  onClick={() => setShowIngest(true)}
                  disabled={!selectedSensorId}
                >
                  ＋ Ingest
                </button>
              )}
            </div>
          </div>

          <div className="grid three-col" style={{ marginBottom: 12 }}>
            <div className="feature-box" style={{ background: "#ffffff" }}>
              <small className="muted">LATEST VALUE</small>
              <div className="feature-value">
                {latest ? `${latest.value} ${latest.unit}` : "—"}
              </div>
              <div className="small muted">
                Limit: {selectedSensor?.max_threshold ?? "—"} {selectedSensor?.unit || ""}
              </div>
            </div>
            <div className="feature-box" style={{ background: "#ffffff" }}>
              <small className="muted">DATA QUALITY</small>
              <div className="feature-value good-text">{readings.length > 0 ? `${qualityPct}%` : "—"}</div>
              <div className="small muted">{goodCount}/{readings.length} GOOD samples</div>
            </div>
            <div className="feature-box" style={{ background: "#ffffff" }}>
              <small className="muted">LAST SAMPLE</small>
              <div className="feature-value" style={{ fontSize: 15, marginTop: 12 }}>
                {latest ? new Date(latest.recorded_at).toLocaleTimeString() : "—"}
              </div>
              <div className="small muted">
                {latest ? new Date(latest.recorded_at).toLocaleDateString() : "No data"}
              </div>
            </div>
          </div>

          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            <StatusPill value={latest?.quality_status || "INFO"} label={latest ? `Signal ${latest.quality_status}` : "Awaiting data"} />
            <StatusPill value={selectedSensor?.status || "INFO"} label={selectedSensor ? `Sensor ${selectedSensor.status}` : "Fleet view"} />
            <span className="pill info">{selectedSensor ? `${selectedSensor.sampling_rate_hz} Hz` : "Multi-rate"}</span>
          </div>
        </div>

        <div className="card accent-dark">
          <div className="card-head">
            <div>
              <h3>Signal Envelope Stats</h3>
              <div className="small muted">Calculated from active window</div>
            </div>
          </div>
          <div className="grid two-col" style={{ gap: 10 }}>
            <div className="feature-box">
              <small className="muted">MIN</small>
              <div className="feature-value">{vals.length ? minVal.toFixed(2) : "—"}</div>
            </div>
            <div className="feature-box">
              <small className="muted">MAX</small>
              <div className="feature-value bad-text">{vals.length ? maxVal.toFixed(2) : "—"}</div>
            </div>
            <div className="feature-box">
              <small className="muted">DELTA (RANGE)</small>
              <div className="feature-value warn-text">{vals.length ? deltaVal.toFixed(2) : "—"}</div>
            </div>
            <div className="feature-box">
              <small className="muted">OUT OF RANGE</small>
              <div className="feature-value">
                {readings.filter((r) => r.quality_status === "OUT_OF_RANGE").length}
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Middle 2-column chart + sensor quality bar strip (2nd image) */}
      <div className="grid main-grid" style={{ marginBottom: 16 }}>
        <div className="card">
          <div className="card-head">
            <div>
              <h3>{selectedSensor ? `${selectedSensor.sensor_type} Trend (${selectedSensor.name})` : "Telemetry Trend"}</h3>
              <div className="small muted">Live measured values with threshold overlay</div>
            </div>
            <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
              <span className="pill good">Good</span>
              <span className="pill warn">Warning</span>
              <span className="pill bad">Limit</span>
              <button
                className="btn sm"
                onClick={() => setShowThresholds((v) => !v)}
              >
                {showThresholds ? "Hide threshold" : "Show threshold"}
              </button>
            </div>
          </div>
          <TrendChart
            points={chartPoints}
            stroke="#007a94"
            threshold={showThresholds ? selectedSensor?.max_threshold ?? null : null}
            unit={selectedSensor?.unit || latest?.unit || ""}
          />
        </div>

        <div className="card tint-peacock">
          <div className="card-head">
            <h3>Sample Quality Strip</h3>
            <span className="pill info">{readings.length} pts</span>
          </div>
          {readings.length === 0 ? (
            <EmptyState message="No samples ingested yet." />
          ) : (
            <div className="signal-bar-strip">
              {readings.slice(-24).map((r) => {
                const hPct = r.quality_status === "GOOD" ? 92 : r.quality_status === "OUT_OF_RANGE" ? 42 : 64;
                const bg =
                  r.quality_status === "GOOD"
                    ? "linear-gradient(180deg, #38a3d1, #007a94)"
                    : r.quality_status === "OUT_OF_RANGE"
                    ? "linear-gradient(180deg, #f0717e, #c93b4b)"
                    : "linear-gradient(180deg, #f5b942, #c98212)";
                return (
                  <div
                    key={r.id}
                    className="signal-bar"
                    style={{ height: `${hPct}%`, background: bg }}
                    title={`${r.value} ${r.unit} (${r.quality_status})`}
                  />
                );
              })}
            </div>
          )}
          <div className="detail" style={{ marginTop: 12 }}>
            <span>Calibration date</span>
            <b>{selectedSensor?.calibration_date || "Not recorded"}</b>
          </div>
          <div className="detail">
            <span>Last seen</span>
            <b>{selectedSensor ? formatDateTime(selectedSensor.last_seen_at) : "—"}</b>
          </div>
        </div>
      </div>

      {/* Bottom 3 radial gauges (2nd image) */}
      <div className="grid three-col" style={{ marginBottom: 16 }}>
        <RadialGauge label="Average" value={avgVal} max={gaugeMax} unit={selectedSensor?.unit || latest?.unit || ""} color="#007a94" />
        <RadialGauge label="Peak Value" value={maxVal} max={gaugeMax} unit={selectedSensor?.unit || latest?.unit || ""} color="#0b2540" />
        <RadialGauge label="Quality Score" value={qualityPct} max={100} unit="% GOOD" color="#0f9d76" />
      </div>

      {/* Historical table */}
      <div className="card table-card">
        <div className="card-head">
          <h3>Historical sensor readings</h3>
          <span className="small muted">{loading ? "Loading..." : `${readings.length} record(s)`}</span>
        </div>
        {readings.length === 0 ? (
          <EmptyState message="No readings recorded yet." />
        ) : (
          <table>
            <thead>
              <tr>
                <th>Sensor</th>
                <th>Value</th>
                <th>Quality</th>
                <th>Recorded at</th>
              </tr>
            </thead>
            <tbody>
              {[...readings].reverse().slice(0, 25).map((r) => (
                <tr key={r.id}>
                  <td className="asset-name">{r.sensor_name}</td>
                  <td>
                    {r.value} {r.unit}
                  </td>
                  <td>
                    <StatusPill value={r.quality_status} />
                  </td>
                  <td>{formatDateTime(r.recorded_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {showIngest && selectedSensor && (
        <Modal title={`Ingest reading · ${selectedSensor.name}`} onClose={() => setShowIngest(false)}>
          <form onSubmit={handleIngest}>
            <div className="form-field">
              <label>Measured value ({selectedSensor.unit}) *</label>
              <input
                type="number"
                step="any"
                value={readingValue}
                onChange={(e) => setReadingValue(e.target.value)}
                required
              />
            </div>
            <button className="btn primary" style={{ width: "100%" }}>
              Submit reading
            </button>
          </form>
        </Modal>
      )}
    </div>
  );
};
