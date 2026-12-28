/**
 * Static preview dataset adapter used ONLY when the React app is deployed to a
 * static host (e.g., Vercel) without a connected Django backend (`VITE_API_BASE_URL`
 * unset). Live deployments with a reachable Django API bypass this completely.
 *
 * Diagnostics metrics match the verified `cwru-1.0` evaluation results from
 * Case Western Reserve University Bearing Data Center (12 kHz DE, 0 HP).
 */

import type {
  AlertItem,
  AuditLog,
  DashboardSummary,
  DiagnosticReport,
  Equipment,
  HealthStatus,
  MaintenanceSchedule,
  Organization,
  PerformanceReport,
  Sensor,
  SensorReading,
  UserProfile,
  WorkOrder,
} from "../types";

export const PREVIEW_USER: UserProfile = {
  id: 1,
  username: "ops_preview",
  email: "ops@pumppulse-ai.local",
  first_name: "Operations",
  last_name: "Workspace",
  phone: null,
  role: "ADMIN",
  organization: 1,
  organization_name: "North Plant Operations",
  is_active: true,
};

const NOW = Date.now();
const isoAgo = (minutes: number) => new Date(NOW - minutes * 60_000).toISOString();
const dateOffset = (days: number) => new Date(NOW + days * 86_400_000).toISOString().slice(0, 10);

const ORGS: Organization[] = [
  {
    id: 1,
    name: "North Plant Operations",
    slug: "north-plant-operations",
    description: "Primary rotating equipment monitoring workspace (static preview until Django API URL is configured).",
    contact_email: "ops@pumppulse-ai.local",
    is_active: true,
    created_at: isoAgo(60 * 24 * 30),
    updated_at: isoAgo(15),
  },
];

const EQUIPMENT: Equipment[] = [
  {
    id: 1,
    organization: 1,
    organization_name: "North Plant Operations",
    name: "Centrifugal Pump P-102",
    equipment_type: "PUMP",
    manufacturer: "FlowServe",
    model_number: "FS-400C",
    serial_number: "PMP-0102",
    location: "North Plant · Line A · Bay 2",
    pump_type: "Centrifugal",
    motor_rating_kw: 75,
    rated_rpm: 1480,
    rated_flow_m3h: 220,
    rated_head_m: 48,
    status: "CRITICAL",
    installed_date: dateOffset(-920),
    notes: "CWRU 0.007 in inner-race test-rig reference profile attached for preview.",
    sensor_count: 4,
    created_at: isoAgo(60 * 24 * 90),
    updated_at: isoAgo(10),
  },
  {
    id: 2,
    organization: 1,
    organization_name: "North Plant Operations",
    name: "Cooling Pump P-208",
    equipment_type: "PUMP",
    manufacturer: "Sulzer",
    model_number: "SZ-220H",
    serial_number: "PMP-0208",
    location: "North Plant · Utilities",
    pump_type: "Centrifugal",
    motor_rating_kw: 45,
    rated_rpm: 1485,
    rated_flow_m3h: 180,
    rated_head_m: 34,
    status: "WARNING",
    installed_date: dateOffset(-740),
    notes: "CWRU 0.007 in ball-fault reference profile attached for preview.",
    sensor_count: 4,
    created_at: isoAgo(60 * 24 * 80),
    updated_at: isoAgo(22),
  },
  {
    id: 3,
    organization: 1,
    organization_name: "North Plant Operations",
    name: "Process Pump P-114",
    equipment_type: "PUMP",
    manufacturer: "KSB",
    model_number: "KS-180P",
    serial_number: "PMP-0114",
    location: "North Plant · Line A · Bay 4",
    pump_type: "Centrifugal",
    motor_rating_kw: 37,
    rated_rpm: 1490,
    rated_flow_m3h: 140,
    rated_head_m: 30,
    status: "WARNING",
    installed_date: dateOffset(-610),
    notes: "Elevated noise / signal-quality monitoring preview.",
    sensor_count: 4,
    created_at: isoAgo(60 * 24 * 60),
    updated_at: isoAgo(35),
  },
  {
    id: 4,
    organization: 1,
    organization_name: "North Plant Operations",
    name: "Transfer Pump P-305",
    equipment_type: "PUMP_MOTOR_SET",
    manufacturer: "Grundfos",
    model_number: "GF-305T",
    serial_number: "PMP-0305",
    location: "North Plant · Line C",
    pump_type: "Transfer",
    motor_rating_kw: 30,
    rated_rpm: 1495,
    rated_flow_m3h: 110,
    rated_head_m: 28,
    status: "OPERATIONAL",
    installed_date: dateOffset(-480),
    notes: "Normal CWRU baseline reference profile.",
    sensor_count: 4,
    created_at: isoAgo(60 * 24 * 50),
    updated_at: isoAgo(40),
  },
  {
    id: 5,
    organization: 1,
    organization_name: "North Plant Operations",
    name: "Booster Pump P-411",
    equipment_type: "PUMP",
    manufacturer: "Wilo",
    model_number: "WL-411B",
    serial_number: "PMP-0411",
    location: "North Plant · Water Wing",
    pump_type: "Booster",
    motor_rating_kw: 22,
    rated_rpm: 2950,
    rated_flow_m3h: 95,
    rated_head_m: 62,
    status: "OPERATIONAL",
    installed_date: dateOffset(-390),
    notes: "Healthy operating preview asset.",
    sensor_count: 4,
    created_at: isoAgo(60 * 24 * 45),
    updated_at: isoAgo(50),
  },
];

const SENSORS: Sensor[] = [
  {
    id: 1,
    organization: 1,
    equipment: 1,
    equipment_name: "Centrifugal Pump P-102",
    name: "VIB-0102",
    sensor_type: "VIBRATION",
    unit: "mm/s",
    sampling_rate_hz: 12000,
    min_threshold: 0,
    max_threshold: 7.1,
    warning_threshold: 5.6,
    critical_threshold: 7.1,
    status: "ACTIVE",
    calibration_date: dateOffset(-52),
    last_seen_at: isoAgo(4),
    configuration: { source: "CWRU Bearing Data Center (preview)" },
    created_at: isoAgo(60 * 24 * 90),
    updated_at: isoAgo(4),
  },
  {
    id: 2,
    organization: 1,
    equipment: 1,
    equipment_name: "Centrifugal Pump P-102",
    name: "TMP-0102",
    sensor_type: "TEMPERATURE",
    unit: "°C",
    sampling_rate_hz: 1,
    min_threshold: 10,
    max_threshold: 80,
    warning_threshold: 65,
    critical_threshold: 80,
    status: "ACTIVE",
    calibration_date: dateOffset(-60),
    last_seen_at: isoAgo(4),
    configuration: {},
    created_at: isoAgo(60 * 24 * 90),
    updated_at: isoAgo(4),
  },
  {
    id: 3,
    organization: 1,
    equipment: 2,
    equipment_name: "Cooling Pump P-208",
    name: "VIB-0208",
    sensor_type: "VIBRATION",
    unit: "mm/s",
    sampling_rate_hz: 12000,
    min_threshold: 0,
    max_threshold: 7.1,
    warning_threshold: 5.6,
    critical_threshold: 7.1,
    status: "ACTIVE",
    calibration_date: dateOffset(-71),
    last_seen_at: isoAgo(7),
    configuration: {},
    created_at: isoAgo(60 * 24 * 80),
    updated_at: isoAgo(7),
  },
  {
    id: 4,
    organization: 1,
    equipment: 4,
    equipment_name: "Transfer Pump P-305",
    name: "VIB-0305",
    sensor_type: "VIBRATION",
    unit: "mm/s",
    sampling_rate_hz: 12000,
    min_threshold: 0,
    max_threshold: 7.1,
    warning_threshold: 5.6,
    critical_threshold: 7.1,
    status: "ACTIVE",
    calibration_date: dateOffset(-31),
    last_seen_at: isoAgo(2),
    configuration: {},
    created_at: isoAgo(60 * 24 * 50),
    updated_at: isoAgo(2),
  },
];

const VIB_SERIES = [3.1, 3.3, 3.5, 3.4, 3.8, 4.1, 4.3, 4.6, 4.9, 5.2, 5.6, 6.1, 6.7, 7.4, 7.8, 8.4];
const READINGS: SensorReading[] = VIB_SERIES.map((val, idx) => ({
  id: idx + 1,
  organization: 1,
  sensor: 1,
  sensor_name: "VIB-0102",
  equipment_id: 1,
  value: val,
  unit: "mm/s",
  quality_status: val > 7.1 ? "OUT_OF_RANGE" : "GOOD",
  recorded_at: isoAgo((VIB_SERIES.length - 1 - idx) * 60),
  timestamp: isoAgo((VIB_SERIES.length - 1 - idx) * 60),
  metadata: { mode: "static_preview" },
}));

const DIAGNOSTICS: DiagnosticReport[] = [
  {
    id: 1,
    organization: 1,
    equipment: 1,
    equipment_name: "Centrifugal Pump P-102",
    sensor: 1,
    sensor_name: "VIB-0102",
    telemetry_batch: null,
    idempotency_key: "cwru-preview-105",
    prediction_label: "anomaly",
    anomaly_score: 0.87,
    decision_score: -0.37,
    fault_type: "inner_race_fault",
    confidence_score: 0.96,
    uncertainty_indicator: "LOW",
    quality_checks: {
      is_usable: true,
      quality_status: "GOOD",
      quality_score: 0.96,
      sample_count: 1024,
      missing_count: 0,
      non_finite_count: 0,
      out_of_range_count: 0,
      is_flatline: false,
      noise_level: "LOW",
      flags: [],
    },
    features: {
      rms: 0.2914,
      peak: 1.184,
      std: 0.2909,
      crest_factor: 4.063,
      skewness: 0.042,
      kurtosis: 2.841,
      dominant_frequency_hz: 2812.5,
      spectral_centroid_hz: 2740.2,
      spectral_energy: 0.0849,
    },
    explanation: {
      method: "baseline_zscore_deviation",
      is_genuine_shap: false,
      attributions: { rms: 76.5, std: 76.5, peak: 43.1, kurtosis: 16.2 },
      note: "Verified offline evaluation on CWRU Bearing Data Center (12 kHz DE, 0 HP, model cwru-1.0). Decision support only — not a technician-confirmed fault.",
    },
    explanation_method: "baseline_zscore_deviation",
    model_name: "IsolationForest",
    model_version: "cwru-1.0",
    inference_status: "COMPLETED",
    error_message: "",
    recommendation: "Abnormal vibration signature relative to CWRU Normal baseline (IsolationForest test F1=0.9863). Inspect bearing condition, shaft alignment, and mounting before confirming fault.",
    created_by: 1,
    created_at: isoAgo(18),
  },
  {
    id: 2,
    organization: 1,
    equipment: 4,
    equipment_name: "Transfer Pump P-305",
    sensor: 4,
    sensor_name: "VIB-0305",
    telemetry_batch: null,
    idempotency_key: "cwru-preview-97",
    prediction_label: "normal",
    anomaly_score: 0.14,
    decision_score: 0.36,
    fault_type: "normal",
    confidence_score: 0.98,
    uncertainty_indicator: "LOW",
    quality_checks: {
      is_usable: true,
      quality_status: "GOOD",
      quality_score: 0.99,
      sample_count: 1024,
      missing_count: 0,
      non_finite_count: 0,
      out_of_range_count: 0,
      is_flatline: false,
      noise_level: "LOW",
      flags: [],
    },
    features: {
      rms: 0.0734,
      peak: 0.2211,
      std: 0.0723,
      crest_factor: 3.013,
      skewness: -0.04,
      kurtosis: -0.247,
      dominant_frequency_hz: 1028.99,
      spectral_centroid_hz: 1120.4,
      spectral_energy: 0.0054,
    },
    explanation: {
      method: "baseline_zscore_deviation",
      is_genuine_shap: false,
      attributions: { rms: 0.04, std: 0.03, peak: 0.08 },
      note: "Within CWRU Normal baseline envelope (cwru-1.0).",
    },
    explanation_method: "baseline_zscore_deviation",
    model_name: "IsolationForest",
    model_version: "cwru-1.0",
    inference_status: "COMPLETED",
    error_message: "",
    recommendation: "Operating signature appears within baseline normal envelope. Continue routine monitoring.",
    created_by: 1,
    created_at: isoAgo(44),
  },
];

const ALERTS: AlertItem[] = [
  {
    id: 1,
    organization: 1,
    equipment: 1,
    equipment_name: "Centrifugal Pump P-102",
    sensor: 1,
    sensor_name: "VIB-0102",
    diagnostic_report: 1,
    message: "Vibration exceeded 7.1 mm/s limit on P-102. Verify mounting, alignment, and bearing condition.",
    severity: "CRITICAL",
    status: "OPEN",
    resolved: false,
    acknowledged_by: null,
    acknowledged_at: null,
    resolved_at: null,
    created_at: isoAgo(18),
  },
  {
    id: 2,
    organization: 1,
    equipment: 2,
    equipment_name: "Cooling Pump P-208",
    sensor: 3,
    sensor_name: "VIB-0208",
    diagnostic_report: null,
    message: "Elevated vibration trend detected on Cooling Pump P-208. Review operating load and cooling flow.",
    severity: "WARNING",
    status: "ACKNOWLEDGED",
    resolved: false,
    acknowledged_by: 1,
    acknowledged_at: isoAgo(50),
    resolved_at: null,
    created_at: isoAgo(95),
  },
  {
    id: 3,
    organization: 1,
    equipment: 4,
    equipment_name: "Transfer Pump P-305",
    sensor: 4,
    sensor_name: "VIB-0305",
    diagnostic_report: 2,
    message: "Telemetry stream verified within normal baseline.",
    severity: "INFO",
    status: "RESOLVED",
    resolved: true,
    acknowledged_by: 1,
    acknowledged_at: isoAgo(240),
    resolved_at: isoAgo(180),
    created_at: isoAgo(260),
  },
];

const WORK_ORDERS: WorkOrder[] = [
  {
    id: 41,
    organization: 1,
    equipment: 1,
    equipment_name: "Centrifugal Pump P-102",
    alert: 1,
    title: "Vibration & bearing inspection",
    description: "Inspect drive-end bearing, shaft alignment, and baseplate bolts.",
    priority: "CRITICAL",
    status: "OPEN",
    assigned_to: 1,
    assigned_to_username: "R. Kumar",
    scheduled_date: dateOffset(0),
    due_date: dateOffset(0),
    completed: false,
    completed_at: null,
    completion_notes: "",
    created_by: 1,
    created_at: isoAgo(15),
    updated_at: isoAgo(15),
  },
  {
    id: 40,
    organization: 1,
    equipment: 2,
    equipment_name: "Cooling Pump P-208",
    alert: 2,
    title: "Bearing temperature verification",
    description: "Verify RTD calibration and cooling jacket differential pressure.",
    priority: "HIGH",
    status: "IN_PROGRESS",
    assigned_to: 1,
    assigned_to_username: "S. Priya",
    scheduled_date: dateOffset(0),
    due_date: dateOffset(1),
    completed: false,
    completed_at: null,
    completion_notes: "",
    created_by: 1,
    created_at: isoAgo(85),
    updated_at: isoAgo(30),
  },
  {
    id: 38,
    organization: 1,
    equipment: 4,
    equipment_name: "Transfer Pump P-305",
    alert: null,
    title: "Routine lubrication service",
    description: "Quarterly bearing lubrication and post-service vibration check.",
    priority: "LOW",
    status: "COMPLETED",
    assigned_to: 1,
    assigned_to_username: "R. Kumar",
    scheduled_date: dateOffset(-5),
    due_date: dateOffset(-4),
    completed: true,
    completed_at: isoAgo(60 * 24 * 4),
    completion_notes: "Completed; post-service readings within normal envelope.",
    created_by: 1,
    created_at: isoAgo(60 * 24 * 7),
    updated_at: isoAgo(60 * 24 * 4),
  },
];

const SCHEDULES: MaintenanceSchedule[] = [
  {
    id: 1,
    organization: 1,
    equipment: 1,
    equipment_name: "Centrifugal Pump P-102",
    title: "Monthly vibration spectrum review",
    description: "Review FFT spectrum peaks against baseline.",
    frequency_days: 30,
    next_due_date: dateOffset(5),
    last_completed_at: null,
    assigned_to: 1,
    is_active: true,
    created_at: isoAgo(60 * 24 * 30),
  },
  {
    id: 2,
    organization: 1,
    equipment: 2,
    equipment_name: "Cooling Pump P-208",
    title: "Quarterly bearing lubrication",
    description: "Lubricate DE/NDE bearings and log grease quantity.",
    frequency_days: 90,
    next_due_date: dateOffset(14),
    last_completed_at: null,
    assigned_to: 1,
    is_active: true,
    created_at: isoAgo(60 * 24 * 30),
  },
];

const REPORTS: PerformanceReport[] = [
  {
    id: 1,
    organization: 1,
    organization_name: "North Plant Operations",
    title: "CWRU Baseline Evaluation Summary (cwru-1.0)",
    report_type: "ANOMALY_TREND",
    summary: "594 non-overlapping 12 kHz windows (414 train / 180 test). IsolationForest F1=0.9863, ROC-AUC=1.0000; RandomForest 4-class macro F1=1.0000.",
    metrics: { model_version: "cwru-1.0", total_windows: 594 },
    period_start: dateOffset(-7),
    period_end: dateOffset(0),
    generated_by: 1,
    created_at: isoAgo(60),
  },
];

const AUDIT_LOGS: AuditLog[] = [
  {
    id: 1,
    organization: 1,
    user: 1,
    username: "ops_preview",
    action: "PREVIEW_MODE",
    resource_type: "Workspace",
    resource_id: "1",
    metadata: { note: "Configure VITE_API_BASE_URL to connect live Django + PostgreSQL + Flask API." },
    ip_address: null,
    created_at: isoAgo(1),
  },
];

const SUMMARY: DashboardSummary = {
  plant_health_score: 74.0,
  average_asset_health_score: 74.0,
  equipment: { total: EQUIPMENT.length, by_status: { OPERATIONAL: 2, WARNING: 2, CRITICAL: 1 } },
  sensors: { total: SENSORS.length, by_status: { ACTIVE: SENSORS.length } },
  telemetry: { readings_total: READINGS.length, batches_total: DIAGNOSTICS.length },
  alerts: { open: 2, critical_open: 1, resolved: 1 },
  diagnostics: { total: DIAGNOSTICS.length, anomalies: 1, failed: 0 },
  maintenance: { open: 2, overdue: 0, completed: 1 },
  downtime: {
    event_count: 1,
    total_hours: 2.5,
    planned_hours: 0,
    unplanned_hours: 2.5,
    mttr_hours: 2.5,
    mtbf_hours: null,
    by_asset: [{ equipment_name: "Centrifugal Pump P-102", hours: 2.5 }],
  },
  energy: {
    record_count: 2,
    total_kwh: 318.4,
    top_assets: [
      { equipment_id: 1, equipment_name: "Centrifugal Pump P-102", energy_kwh: 204.2 },
      { equipment_id: 2, equipment_name: "Cooling Pump P-208", energy_kwh: 114.2 },
    ],
  },
  recent_maintenance: [
    {
      id: 1,
      equipment__name: "Transfer Pump P-305",
      maintenance_type: "PREVENTIVE",
      service_date: dateOffset(-4),
      fault_category: "",
      failure_recorded: false,
    },
  ],
};

const HEALTH: HealthStatus = {
  status: "degraded",
  django: "static_preview",
  database: { status: "connect_backend", engine: "PostgreSQL (render.yaml ready)", error: null },
  flask_ai_service: { status: "offline", service: "pumppulse-ai", model_loaded: false, model_version: "cwru-1.0" },
};

function paginate<T>(items: T[]) {
  return { count: items.length, next: null, previous: null, results: items };
}

export function resolvePreviewGet(url: string): unknown {
  const [path, qs = ""] = url.split("?");
  const params = new URLSearchParams(qs);
  if (path.endsWith("/auth/me/")) return PREVIEW_USER;
  if (path.endsWith("/dashboard/summary/")) return SUMMARY;
  if (path.endsWith("/health/")) return HEALTH;
  if (path.endsWith("/organizations/")) return paginate(ORGS);
  if (path.endsWith("/users/")) return paginate([PREVIEW_USER]);
  if (path.endsWith("/audit-logs/")) return paginate(AUDIT_LOGS);
  if (path.endsWith("/equipment/")) return paginate(EQUIPMENT);
  if (path.includes("/equipment/") && path.endsWith("/health/")) {
    const id = Number(path.split("/equipment/")[1].split("/")[0]);
    const eq = EQUIPMENT.find((e) => e.id === id) || EQUIPMENT[0];
    const score = eq.status === "CRITICAL" ? 45 : eq.status === "WARNING" ? 72 : 95;
    return {
      equipment_id: eq.id,
      equipment_name: eq.name,
      score,
      status_band: eq.status === "CRITICAL" ? "CRITICAL" : eq.status === "WARNING" ? "WARNING" : "HEALTHY",
      methodology: "Transparent rule-based score (100 minus alerts, abnormal sensor ratio, AI anomaly flag, and overdue work orders).",
      sensor_contributions: SENSORS.filter((s) => s.equipment === eq.id).map((s) => ({
        sensor_id: s.id,
        name: s.name,
        sensor_type: s.sensor_type,
        unit: s.unit,
        status: s.status,
        sample_count: READINGS.filter((r) => r.sensor === s.id).length,
        abnormal_count: READINGS.filter((r) => r.sensor === s.id && r.quality_status !== "GOOD").length,
        latest_value: READINGS.filter((r) => r.sensor === s.id).slice(-1)[0]?.value ?? null,
        health_contribution: eq.status === "CRITICAL" ? 68 : 96,
      })),
      degrading_factors: eq.status === "CRITICAL" ? [{ factor: "Active Alerts", penalty: 25, detail: "1 critical open alert." }, { factor: "Latest AI Anomaly", penalty: 20, detail: "cwru-1.0 flagged possible anomaly." }] : [],
      evidence: eq.status === "CRITICAL" ? ["Open critical alert on VIB-0102.", "Anomaly score 0.87 (cwru-1.0)."] : [],
      recommended_actions: ["Continue routine condition monitoring and inspect flagged alerts."],
    };
  }
  if (path.endsWith("/sensors/")) return paginate(SENSORS);
  if (path.endsWith("/telemetry/")) return paginate(READINGS);
  if (path.endsWith("/sensor-comparison/")) {
    return {
      equipment_id: Number(params.get("equipment") || "1"),
      mode: "historical_latest_available",
      series: SENSORS.slice(0, 2).map((s) => ({
        sensor_id: s.id,
        name: s.name,
        sensor_type: s.sensor_type,
        unit: s.unit,
        max_threshold: s.max_threshold,
        status: s.status,
        points: READINGS.filter((r) => r.sensor === s.id).map((r) => ({ value: r.value, quality_status: r.quality_status, recorded_at: r.recorded_at })),
      })),
    };
  }
  if (path.endsWith("/diagnostics/")) return paginate(DIAGNOSTICS);
  if (path.endsWith("/alerts/")) return paginate(ALERTS);
  if (path.endsWith("/maintenance/")) return paginate(WORK_ORDERS);
  if (path.endsWith("/maintenance-schedules/")) return paginate(SCHEDULES);
  if (path.endsWith("/maintenance-history/recurring-failures/")) {
    return {
      total_records: 1,
      total_failures: 0,
      frequently_failing_assets: [],
      repeated_fault_categories: [],
      repeated_components_replaced: [],
    };
  }
  if (path.endsWith("/maintenance-history/")) {
    return paginate([
      {
        id: 1,
        equipment: 4,
        equipment_name: "Transfer Pump P-305",
        maintenance_type: "PREVENTIVE",
        service_date: dateOffset(-4),
        fault_category: "",
        repair_action: "Routine quarterly bearing lubrication.",
        components_replaced: "",
        technician_observations: "Normal post-service readings.",
        failure_recorded: false,
        repair_cost: null,
      },
    ]);
  }
  if (path.endsWith("/reports/analytics/")) {
    const cat = params.get("category") || "asset_health";
    if (cat === "downtime") return { category: cat, summary: SUMMARY.downtime, rows: SUMMARY.downtime?.by_asset || [] };
    if (cat === "energy") return { category: cat, summary: SUMMARY.energy, rows: SUMMARY.energy?.top_assets || [] };
    if (cat === "asset_health") {
      return {
        category: cat,
        summary: { average_score: 74.0, asset_count: EQUIPMENT.length },
        rows: EQUIPMENT.map((e) => ({
          equipment_id: e.id,
          equipment_name: e.name,
          status_band: e.status === "CRITICAL" ? "CRITICAL" : e.status === "WARNING" ? "WARNING" : "HEALTHY",
          score: e.status === "CRITICAL" ? 45 : e.status === "WARNING" ? 72 : 95,
        })),
      };
    }
    return { category: cat, summary: {}, rows: [] };
  }
  if (path.endsWith("/reports/")) return paginate(REPORTS);
  return paginate([]);
}
