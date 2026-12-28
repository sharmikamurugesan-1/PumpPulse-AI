import React, { useCallback, useEffect, useState } from "react";
import { api, extractErrorMessage } from "../api/client";
import { EmptyState, Modal, StatusPill, formatDate } from "../components/Common";
import { useAuth } from "../context/AuthContext";
import type { AssetHealthScore, Equipment, PaginatedResponse, Sensor } from "../types";

export const AssetsPage: React.FC<{
  notify: (msg: string, isError?: boolean) => void;
  refreshKey: number;
}> = ({ notify, refreshKey }) => {
  const { canWrite } = useAuth();
  const [assets, setAssets] = useState<Equipment[]>([]);
  const [sensors, setSensors] = useState<Sensor[]>([]);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [typeFilter, setTypeFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [selectedAsset, setSelectedAsset] = useState<Equipment | null>(null);
  const [selectedHealth, setSelectedHealth] = useState<AssetHealthScore | null>(null);
  const [showAddAsset, setShowAddAsset] = useState(false);
  const [showAddSensor, setShowAddSensor] = useState(false);

  const [assetForm, setAssetForm] = useState({
    name: "",
    equipment_type: "PUMP",
    manufacturer: "",
    model_number: "",
    serial_number: "",
    location: "",
    pump_type: "",
    status: "OPERATIONAL",
  });

  const [sensorForm, setSensorForm] = useState({
    equipment: "",
    name: "",
    sensor_type: "VIBRATION",
    unit: "mm/s",
    sampling_rate_hz: "1000",
    min_threshold: "",
    max_threshold: "",
  });

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams();
      if (search.trim()) params.set("search", search.trim());
      if (statusFilter) params.set("status", statusFilter);
      if (typeFilter) params.set("equipment_type", typeFilter);
      const [eqRes, sRes] = await Promise.all([
        api.get<PaginatedResponse<Equipment>>(`/api/v1/equipment/?${params.toString()}`),
        api.get<PaginatedResponse<Sensor>>("/api/v1/sensors/"),
      ]);
      setAssets(eqRes.data.results);
      setSensors(sRes.data.results);
    } catch (err) {
      notify(extractErrorMessage(err, "Failed to load assets."), true);
    } finally {
      setLoading(false);
    }
  }, [search, statusFilter, typeFilter, notify]);

  useEffect(() => {
    load();
  }, [load, refreshKey]);

  const handleCreateAsset = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post("/api/v1/equipment/", assetForm);
      notify("Asset registered successfully.");
      setShowAddAsset(false);
      setAssetForm({
        name: "",
        equipment_type: "PUMP",
        manufacturer: "",
        model_number: "",
        serial_number: "",
        location: "",
        pump_type: "",
        status: "OPERATIONAL",
      });
      load();
    } catch (err) {
      notify(extractErrorMessage(err, "Could not create asset."), true);
    }
  };

  const handleCreateSensor = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post("/api/v1/sensors/", {
        equipment: Number(sensorForm.equipment),
        name: sensorForm.name,
        sensor_type: sensorForm.sensor_type,
        unit: sensorForm.unit,
        sampling_rate_hz: Number(sensorForm.sampling_rate_hz) || 1000,
        min_threshold: sensorForm.min_threshold !== "" ? Number(sensorForm.min_threshold) : null,
        max_threshold: sensorForm.max_threshold !== "" ? Number(sensorForm.max_threshold) : null,
      });
      notify("Sensor registered successfully.");
      setShowAddSensor(false);
      setSensorForm({
        equipment: "",
        name: "",
        sensor_type: "VIBRATION",
        unit: "mm/s",
        sampling_rate_hz: "1000",
        min_threshold: "",
        max_threshold: "",
      });
      load();
    } catch (err) {
      notify(extractErrorMessage(err, "Could not create sensor."), true);
    }
  };

  const assetSensors = selectedAsset
    ? sensors.filter((s) => s.equipment === selectedAsset.id)
    : [];

  return (
    <div>
      <div className="section-head">
        <div>
          <h2>Asset register</h2>
          <p>Equipment hierarchy, specifications and attached sensors</p>
        </div>
        {canWrite && (
          <div className="filters">
            <button
              className="btn"
              onClick={() => {
                if (assets.length > 0) {
                  setSensorForm((f) => ({ ...f, equipment: String(assets[0].id) }));
                }
                setShowAddSensor(true);
              }}
              disabled={assets.length === 0}
            >
              ＋ Add sensor
            </button>
            <button className="btn primary" onClick={() => setShowAddAsset(true)}>
              ＋ Add asset
            </button>
          </div>
        )}
      </div>

      <div className="filters" style={{ marginBottom: 13 }}>
        <input
          className="search"
          placeholder="Search asset, serial or location..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
        <select className="control" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
          <option value="">All conditions</option>
          <option value="OPERATIONAL">Operational</option>
          <option value="WARNING">Warning</option>
          <option value="CRITICAL">Critical</option>
          <option value="MAINTENANCE">Maintenance</option>
          <option value="OFFLINE">Offline</option>
        </select>
        <select className="control" value={typeFilter} onChange={(e) => setTypeFilter(e.target.value)}>
          <option value="">All asset types</option>
          <option value="PUMP">Pump</option>
          <option value="MOTOR">Motor</option>
          <option value="PUMP_MOTOR_SET">Pump-Motor Set</option>
          <option value="COMPRESSOR">Compressor</option>
        </select>
      </div>

      <div className="card table-card">
        {loading ? (
          <EmptyState message="Loading assets..." />
        ) : assets.length === 0 ? (
          <EmptyState message="No assets registered yet. Click '+ Add asset' to register your first pump or motor." />
        ) : (
          <table>
            <thead>
              <tr>
                <th>Asset</th>
                <th>Serial</th>
                <th>Location</th>
                <th>Type</th>
                <th>Sensors</th>
                <th>Condition</th>
                <th>Installed</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {assets.map((a) => (
                <tr key={a.id}>
                  <td className="asset-name">{a.name}</td>
                  <td>{a.serial_number || `ID-${a.id}`}</td>
                  <td>{a.location || "—"}</td>
                  <td>{a.equipment_type}</td>
                  <td>{a.sensor_count}</td>
                  <td>
                    <StatusPill value={a.status} />
                  </td>
                  <td>{formatDate(a.installed_date)}</td>
                  <td>
                    <button
                      className="btn sm"
                      onClick={() => {
                        setSelectedAsset(a);
                        setSelectedHealth(null);
                        api
                          .get<AssetHealthScore>(`/api/v1/equipment/${a.id}/health/`)
                          .then((res) => setSelectedHealth(res.data))
                          .catch(() => setSelectedHealth(null));
                      }}
                    >
                      Details
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      <div className="grid three-col" style={{ marginTop: 14 }}>
        <div className="feature-box">
          <h4>Asset hierarchy</h4>
          <p>Organization → Equipment → Sensors → Telemetry → Diagnostics → Work Orders</p>
        </div>
        <div className="feature-box">
          <h4>Tenant isolation</h4>
          <p>Every asset and sensor record is scoped strictly to your active organization.</p>
        </div>
        <div className="feature-box">
          <h4>Registered sensors</h4>
          <p>{sensors.length} sensor(s) currently configured across {assets.length} asset(s).</p>
        </div>
      </div>

      {selectedAsset && (
        <Modal title={`Asset details · ${selectedAsset.name}`} onClose={() => setSelectedAsset(null)}>
          {selectedHealth && (
            <div className="feature-box" style={{ marginBottom: 12 }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <span className="small muted">ASSET HEALTH SCORE (0–100)</span>
                <StatusPill value={selectedHealth.status_band} />
              </div>
              <div className="feature-value">{selectedHealth.score} / 100</div>
              <div className="bar" style={{ marginTop: 8 }}>
                <i style={{ width: `${selectedHealth.score}%` }} />
              </div>
              <p className="small muted" style={{ marginTop: 8 }}>{selectedHealth.methodology}</p>
              {selectedHealth.degrading_factors.length > 0 && (
                <div style={{ marginTop: 8 }}>
                  {selectedHealth.degrading_factors.map((f, i) => (
                    <div className="detail" key={i}>
                      <span>{f.factor}</span>
                      <b className="bad-text">-{f.penalty}</b>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
          <div className="detail">
            <span>Equipment type</span>
            <b>{selectedAsset.equipment_type}</b>
          </div>
          <div className="detail">
            <span>Status</span>
            <StatusPill value={selectedAsset.status} />
          </div>
          <div className="detail">
            <span>Manufacturer / Model</span>
            <b>
              {selectedAsset.manufacturer || "—"} {selectedAsset.model_number || ""}
            </b>
          </div>
          <div className="detail">
            <span>Serial number</span>
            <b>{selectedAsset.serial_number || "—"}</b>
          </div>
          <div className="detail">
            <span>Location</span>
            <b>{selectedAsset.location || "—"}</b>
          </div>
          <h4 style={{ fontSize: 12, margin: "14px 0 8px" }}>Attached sensors ({assetSensors.length})</h4>
          {assetSensors.length === 0 ? (
            <div className="small muted">No sensors attached to this asset yet.</div>
          ) : (
            assetSensors.map((s) => (
              <div className="detail" key={s.id}>
                <span>
                  {s.name} ({s.sensor_type} · {s.unit})
                </span>
                <StatusPill value={s.status} />
              </div>
            ))
          )}
        </Modal>
      )}

      {showAddAsset && (
        <Modal title="Register new asset" onClose={() => setShowAddAsset(false)}>
          <form onSubmit={handleCreateAsset}>
            <div className="form-field">
              <label>Asset name *</label>
              <input
                value={assetForm.name}
                onChange={(e) => setAssetForm({ ...assetForm, name: e.target.value })}
                placeholder="e.g. Centrifugal Pump P-102"
                required
              />
            </div>
            <div className="grid two-col">
              <div className="form-field">
                <label>Type</label>
                <select
                  value={assetForm.equipment_type}
                  onChange={(e) => setAssetForm({ ...assetForm, equipment_type: e.target.value })}
                >
                  <option value="PUMP">Pump</option>
                  <option value="MOTOR">Motor</option>
                  <option value="PUMP_MOTOR_SET">Pump-Motor Set</option>
                  <option value="COMPRESSOR">Compressor</option>
                  <option value="OTHER">Other</option>
                </select>
              </div>
              <div className="form-field">
                <label>Condition status</label>
                <select
                  value={assetForm.status}
                  onChange={(e) => setAssetForm({ ...assetForm, status: e.target.value })}
                >
                  <option value="OPERATIONAL">Operational</option>
                  <option value="WARNING">Warning</option>
                  <option value="CRITICAL">Critical</option>
                  <option value="MAINTENANCE">Maintenance</option>
                  <option value="OFFLINE">Offline</option>
                </select>
              </div>
            </div>
            <div className="grid two-col">
              <div className="form-field">
                <label>Serial number</label>
                <input
                  value={assetForm.serial_number}
                  onChange={(e) => setAssetForm({ ...assetForm, serial_number: e.target.value })}
                />
              </div>
              <div className="form-field">
                <label>Location</label>
                <input
                  value={assetForm.location}
                  onChange={(e) => setAssetForm({ ...assetForm, location: e.target.value })}
                  placeholder="e.g. Line A · Bay 2"
                />
              </div>
            </div>
            <div className="grid two-col">
              <div className="form-field">
                <label>Manufacturer</label>
                <input
                  value={assetForm.manufacturer}
                  onChange={(e) => setAssetForm({ ...assetForm, manufacturer: e.target.value })}
                />
              </div>
              <div className="form-field">
                <label>Model number</label>
                <input
                  value={assetForm.model_number}
                  onChange={(e) => setAssetForm({ ...assetForm, model_number: e.target.value })}
                />
              </div>
            </div>
            <button className="btn primary" style={{ width: "100%" }}>
              Register asset
            </button>
          </form>
        </Modal>
      )}

      {showAddSensor && (
        <Modal title="Register new sensor" onClose={() => setShowAddSensor(false)}>
          <form onSubmit={handleCreateSensor}>
            <div className="form-field">
              <label>Equipment *</label>
              <select
                value={sensorForm.equipment}
                onChange={(e) => setSensorForm({ ...sensorForm, equipment: e.target.value })}
                required
              >
                <option value="">Select equipment</option>
                {assets.map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.name}
                  </option>
                ))}
              </select>
            </div>
            <div className="form-field">
              <label>Sensor name *</label>
              <input
                value={sensorForm.name}
                onChange={(e) => setSensorForm({ ...sensorForm, name: e.target.value })}
                placeholder="e.g. VIB-102-X"
                required
              />
            </div>
            <div className="grid two-col">
              <div className="form-field">
                <label>Measurement type</label>
                <select
                  value={sensorForm.sensor_type}
                  onChange={(e) => {
                    const type = e.target.value;
                    const defaultUnit: Record<string, string> = {
                      VIBRATION: "mm/s",
                      TEMPERATURE: "°C",
                      CURRENT: "A",
                      PRESSURE: "bar",
                      FLOW: "m3/h",
                      SPEED: "RPM",
                    };
                    setSensorForm({
                      ...sensorForm,
                      sensor_type: type,
                      unit: defaultUnit[type] || "",
                    });
                  }}
                >
                  <option value="VIBRATION">Vibration</option>
                  <option value="TEMPERATURE">Temperature</option>
                  <option value="CURRENT">Current</option>
                  <option value="PRESSURE">Pressure</option>
                  <option value="FLOW">Flow</option>
                  <option value="SPEED">Speed</option>
                </select>
              </div>
              <div className="form-field">
                <label>Unit *</label>
                <input
                  value={sensorForm.unit}
                  onChange={(e) => setSensorForm({ ...sensorForm, unit: e.target.value })}
                  required
                />
              </div>
            </div>
            <div className="grid three-col">
              <div className="form-field">
                <label>Sampling (Hz)</label>
                <input
                  type="number"
                  step="any"
                  value={sensorForm.sampling_rate_hz}
                  onChange={(e) => setSensorForm({ ...sensorForm, sampling_rate_hz: e.target.value })}
                  required
                />
              </div>
              <div className="form-field">
                <label>Min threshold</label>
                <input
                  type="number"
                  step="any"
                  value={sensorForm.min_threshold}
                  onChange={(e) => setSensorForm({ ...sensorForm, min_threshold: e.target.value })}
                />
              </div>
              <div className="form-field">
                <label>Max threshold</label>
                <input
                  type="number"
                  step="any"
                  value={sensorForm.max_threshold}
                  onChange={(e) => setSensorForm({ ...sensorForm, max_threshold: e.target.value })}
                />
              </div>
            </div>
            <button className="btn primary" style={{ width: "100%" }}>
              Register sensor
            </button>
          </form>
        </Modal>
      )}
    </div>
  );
};
