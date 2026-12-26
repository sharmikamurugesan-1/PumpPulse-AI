import React, { useCallback, useEffect, useState } from "react";
import { api, extractErrorMessage } from "../api/client";
import { EmptyState, Modal, StatusPill, formatDateTime } from "../components/Common";
import { TrendChart } from "../components/TrendChart";
import { useAuth } from "../context/AuthContext";
import type { PaginatedResponse, Sensor, SensorReading } from "../types";

export const MonitoringPage: React.FC<{
  notify: (msg: string, isError?: boolean) => void;
  refreshKey: number;
}> = ({ notify, refreshKey }) => {
  const { canWrite } = useAuth();
  const [sensors, setSensors] = useState<Sensor[]>([]);
  const [selectedSensorId, setSelectedSensorId] = useState<string>("");
  const [readings, setReadings] = useState<SensorReading[]>([]);
  const [loading, setLoading] = useState(true);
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
      const q = selectedSensorId ? `?sensor=${selectedSensorId}&ordering=recorded_at` : "?ordering=recorded_at";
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
  const qualityPct = readings.length > 0 ? Math.round((goodCount / readings.length) * 100) : null;
  const latest = readings.length > 0 ? readings[readings.length - 1] : null;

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

  return (
    <div>
      <div className="section-head">
        <div>
          <h2>Condition monitoring</h2>
          <p>Live telemetry ingestion, historical trends and sensor data quality</p>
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
                {s.name} · {s.equipment_name} ({s.sensor_type})
              </option>
            ))}
          </select>
          {canWrite && (
            <button
              className="btn primary"
              onClick={() => setShowIngest(true)}
              disabled={!selectedSensorId}
            >
              ＋ Ingest reading
            </button>
          )}
        </div>
      </div>

      <div className="grid kpis">
        <div className="card">
          <div className="kpi-label">Latest reading</div>
          <div className="kpi-value">
            {latest ? (
              <>
                {latest.value} <span style={{ fontSize: 12 }}>{latest.unit}</span>
              </>
            ) : (
              "—"
            )}
          </div>
          <div className="kpi-note">{selectedSensor ? selectedSensor.sensor_type : "All sensors"}</div>
        </div>
        <div className="card">
          <div className="kpi-label">Sample count</div>
          <div className="kpi-value">{readings.length}</div>
          <div className="kpi-note">Returned by API page</div>
        </div>
        <div className="card">
          <div className="kpi-label">Max threshold</div>
          <div className="kpi-value">
            {selectedSensor?.max_threshold !== null && selectedSensor?.max_threshold !== undefined
              ? selectedSensor.max_threshold
              : "—"}
          </div>
          <div className="kpi-note">{selectedSensor?.unit || "Configured per sensor"}</div>
        </div>
        <div className="card">
          <div className="kpi-label">Data quality</div>
          <div className="kpi-value">{qualityPct !== null ? `${qualityPct}%` : "—"}</div>
          <div className="kpi-note">Readings marked GOOD</div>
        </div>
      </div>

      <div className="grid main-grid">
        <div className="card">
          <div className="card-head">
            <div>
              <h3>{selectedSensor ? `${selectedSensor.name} trend` : "Telemetry trend"}</h3>
              <div className="small muted">
                {selectedSensor
                  ? `${selectedSensor.sensor_type} · ${selectedSensor.unit}`
                  : "Select a sensor to overlay its configured threshold"}
              </div>
            </div>
            {latest && <StatusPill value={latest.quality_status} />}
          </div>
          <TrendChart
            points={chartPoints}
            stroke="#63aaff"
            threshold={selectedSensor?.max_threshold ?? null}
            unit={selectedSensor?.unit || latest?.unit || ""}
          />
        </div>

        <div className="card">
          <div className="card-head">
            <h3>Sensor data trust</h3>
            <StatusPill
              value={qualityPct === null ? "INFO" : qualityPct >= 90 ? "GOOD" : qualityPct >= 70 ? "WARNING" : "BAD"}
              label={qualityPct === null ? "No samples" : qualityPct >= 90 ? "Good signal" : "Check sensor"}
            />
          </div>
          <div className="feature-box">
            <div className="small muted">Good-quality sample ratio</div>
            <div className="feature-value">{qualityPct !== null ? `${qualityPct} / 100` : "—"}</div>
            <div className={`bar ${qualityPct !== null && qualityPct >= 90 ? "green" : "amber"}`}>
              <i style={{ width: `${qualityPct ?? 0}%` }} />
            </div>
          </div>
          <div className="detail">
            <span>Out-of-range readings</span>
            <b>{readings.filter((r) => r.quality_status === "OUT_OF_RANGE").length}</b>
          </div>
          <div className="detail">
            <span>Sampling rate</span>
            <b>{selectedSensor ? `${selectedSensor.sampling_rate_hz} Hz` : "—"}</b>
          </div>
          <div className="detail">
            <span>Last calibration</span>
            <b>{selectedSensor?.calibration_date || "Not recorded"}</b>
          </div>
          <div className="detail">
            <span>Last seen</span>
            <b>{selectedSensor ? formatDateTime(selectedSensor.last_seen_at) : "—"}</b>
          </div>
        </div>
      </div>

      <div className="card table-card">
        <div className="card-head">
          <h3>Historical sensor readings</h3>
          <span className="small muted">Latest {readings.length} record(s)</span>
        </div>
        {loading ? (
          <EmptyState message="Loading readings..." />
        ) : readings.length === 0 ? (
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
              {[...readings].reverse().slice(0, 30).map((r) => (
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
              <label>
                Measured value ({selectedSensor.unit}) *
              </label>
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
