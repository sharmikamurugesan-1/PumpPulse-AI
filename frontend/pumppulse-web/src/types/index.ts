export type UserRole = "ADMIN" | "OPERATOR" | "VIEWER";

export interface UserProfile {
  id: number;
  username: string;
  email: string;
  first_name: string;
  last_name: string;
  phone: string | null;
  role: UserRole;
  organization: number | null;
  organization_name: string | null;
  is_active?: boolean;
  date_joined?: string;
}

export interface PaginatedResponse<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface Organization {
  id: number;
  name: string;
  slug: string;
  description: string | null;
  contact_email: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface AuditLog {
  id: number;
  organization: number | null;
  user: number | null;
  username: string | null;
  action: string;
  resource_type: string;
  resource_id: string;
  metadata: Record<string, unknown>;
  ip_address: string | null;
  created_at: string;
}

export interface Equipment {
  id: number;
  organization: number;
  organization_name: string;
  name: string;
  equipment_type: "PUMP" | "MOTOR" | "PUMP_MOTOR_SET" | "COMPRESSOR" | "OTHER";
  manufacturer: string;
  model_number: string | null;
  serial_number: string | null;
  location: string;
  pump_type: string;
  motor_rating_kw: number | null;
  rated_rpm: number | null;
  rated_flow_m3h: number | null;
  rated_head_m: number | null;
  status: "OPERATIONAL" | "WARNING" | "CRITICAL" | "MAINTENANCE" | "OFFLINE";
  installed_date: string | null;
  notes: string;
  sensor_count: number;
  created_at: string;
  updated_at: string;
}

export interface Sensor {
  id: number;
  organization: number;
  equipment: number;
  equipment_name: string;
  name: string;
  sensor_type: "VIBRATION" | "TEMPERATURE" | "CURRENT" | "PRESSURE" | "FLOW" | "SPEED";
  unit: string;
  sampling_rate_hz: number;
  min_threshold: number | null;
  max_threshold: number | null;
  warning_threshold: number | null;
  critical_threshold: number | null;
  status: "ACTIVE" | "INACTIVE" | "FAULTY" | "MAINTENANCE";
  calibration_date: string | null;
  last_seen_at: string | null;
  configuration: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface SensorReading {
  id: number;
  organization: number;
  sensor: number;
  sensor_name: string;
  equipment_id: number;
  value: number;
  unit: string;
  quality_status: "GOOD" | "NOISY" | "MISSING" | "OUT_OF_RANGE" | "UNRELIABLE";
  recorded_at: string;
  timestamp: string;
  metadata: Record<string, unknown>;
}

export interface TelemetryBatch {
  id: number;
  organization: number;
  equipment: number;
  equipment_name: string;
  sensor: number;
  sensor_name: string;
  values: (number | null)[];
  sample_count: number;
  sampling_rate_hz: number;
  unit: string;
  idempotency_key: string | null;
  status: "RECEIVED" | "PROCESSED" | "FAILED";
  quality_summary: Record<string, unknown>;
  recorded_at: string;
  created_at: string;
}

export interface QualityChecks {
  is_usable?: boolean;
  quality_status?: string;
  quality_score?: number;
  sample_count?: number;
  missing_count?: number;
  non_finite_count?: number;
  out_of_range_count?: number;
  is_flatline?: boolean;
  noise_level?: string;
  flags?: string[];
}

export interface DiagnosticReport {
  id: number;
  organization: number;
  equipment: number;
  equipment_name: string;
  sensor: number | null;
  sensor_name: string | null;
  telemetry_batch: number | null;
  idempotency_key: string | null;
  prediction_label: string;
  anomaly_score: number | null;
  decision_score: number | null;
  fault_type: string | null;
  confidence_score: number | null;
  uncertainty_indicator: string;
  quality_checks: QualityChecks;
  features: Record<string, number | Array<{ frequency_hz: number; amplitude: number }>>;
  explanation: {
    method?: string;
    is_genuine_shap?: boolean;
    attributions?: Record<string, number>;
    note?: string;
  };
  explanation_method: string;
  model_name: string;
  model_version: string;
  inference_status: "COMPLETED" | "FAILED" | "SKIPPED";
  error_message: string;
  recommendation: string;
  created_by: number | null;
  created_at: string;
}

export interface AlertItem {
  id: number;
  organization: number;
  equipment: number;
  equipment_name: string;
  sensor: number | null;
  sensor_name: string | null;
  diagnostic_report: number | null;
  message: string;
  severity: "INFO" | "WARNING" | "CRITICAL";
  status: "OPEN" | "ACKNOWLEDGED" | "RESOLVED";
  resolved: boolean;
  acknowledged_by: number | null;
  acknowledged_at: string | null;
  resolved_at: string | null;
  created_at: string;
}

export interface WorkOrder {
  id: number;
  organization: number;
  equipment: number;
  equipment_name: string;
  alert: number | null;
  title: string;
  description: string;
  priority: "LOW" | "MEDIUM" | "HIGH" | "CRITICAL";
  status: "OPEN" | "SCHEDULED" | "IN_PROGRESS" | "COMPLETED" | "CANCELLED";
  assigned_to: number | null;
  assigned_to_username: string | null;
  scheduled_date: string | null;
  due_date: string;
  completed: boolean;
  completed_at: string | null;
  completion_notes: string;
  created_by: number | null;
  created_at: string;
  updated_at: string;
}

export interface MaintenanceSchedule {
  id: number;
  organization: number;
  equipment: number;
  equipment_name: string;
  title: string;
  description: string;
  frequency_days: number;
  next_due_date: string;
  last_completed_at: string | null;
  assigned_to: number | null;
  is_active: boolean;
  created_at: string;
}

export interface PerformanceReport {
  id: number;
  organization: number;
  organization_name: string;
  title: string;
  report_type: "HEALTH_SUMMARY" | "ANOMALY_TREND" | "MAINTENANCE_KPI" | "CUSTOM";
  summary: string;
  metrics: Record<string, unknown>;
  period_start: string | null;
  period_end: string | null;
  generated_by: number | null;
  created_at: string;
}

export interface DashboardSummary {
  plant_health_score?: number | null;
  average_asset_health_score?: number | null;
  equipment: { total: number; by_status: Record<string, number> };
  sensors: { total: number; by_status: Record<string, number> };
  telemetry: { readings_total: number; batches_total: number };
  alerts: { open: number; critical_open: number; resolved: number };
  diagnostics: { total: number; anomalies: number; failed: number };
  maintenance: { open: number; overdue: number; completed: number };
  downtime?: {
    event_count: number;
    total_hours: number;
    planned_hours: number;
    unplanned_hours: number;
    mttr_hours: number | null;
    mtbf_hours: number | null;
    by_asset: Array<{ equipment_name: string; hours: number }>;
  };
  energy?: {
    record_count: number;
    total_kwh: number;
    top_assets: Array<{ equipment_id: number; equipment_name: string; energy_kwh: number }>;
  };
  recent_maintenance?: Array<{
    id: number;
    equipment__name: string;
    maintenance_type: string;
    service_date: string;
    fault_category: string;
    failure_recorded: boolean;
  }>;
}

export interface AssetHealthScore {
  equipment_id: number;
  equipment_name: string;
  score: number;
  status_band: "HEALTHY" | "WARNING" | "CRITICAL";
  methodology: string;
  sensor_contributions: Array<{
    sensor_id: number;
    name: string;
    sensor_type: string;
    unit: string;
    status: string;
    sample_count: number;
    abnormal_count: number;
    latest_value: number | null;
    health_contribution: number | null;
  }>;
  degrading_factors: Array<{ factor: string; penalty: number; detail: string }>;
  evidence: string[];
  recommended_actions: string[];
}

export interface MaintenanceHistoryItem {
  id: number;
  equipment: number;
  equipment_name: string;
  maintenance_type: string;
  service_date: string;
  fault_category: string;
  repair_action: string;
  components_replaced: string;
  technician_observations: string;
  failure_recorded: boolean;
  repair_cost: string | null;
}

export interface RecurringFailuresSummary {
  total_records: number;
  total_failures: number;
  frequently_failing_assets: Array<{ equipment: number; equipment__name: string; failure_count: number }>;
  repeated_fault_categories: Array<{ fault_category: string; count: number }>;
  repeated_components_replaced: Array<{ components_replaced: string; count: number }>;
}

export interface SensorComparisonResponse {
  equipment_id: number;
  mode: string;
  series: Array<{
    sensor_id: number;
    name: string;
    sensor_type: string;
    unit: string;
    max_threshold: number | null;
    status: string;
    points: Array<{ value: number; quality_status: string; recorded_at: string }>;
  }>;
}

export interface AnalyticsReportResponse {
  category: string;
  summary: Record<string, unknown>;
  rows: Array<Record<string, unknown>>;
}

export interface HealthStatus {
  status: "ok" | "degraded" | "error";
  django: string;
  database: { status: string; engine: string; error: string | null };
  flask_ai_service: {
    status: string;
    service?: string;
    model_loaded?: boolean;
    model_version?: string;
    error?: string;
  };
}
