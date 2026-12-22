export type TrendWindow = '7' | '30' | '90' | '365'
export type DimensionCode = 'heart' | 'sleep' | 'fitness' | 'activity' | 'vitality'

export interface MetricDefinition {
  key: string
  label: string
  unit: string
  value_field: string
  aggregation: string
  description: string
  is_core: boolean
  direction: string
  target_low: number | null
  target_high: number | null
  plausible_min: number
  plausible_max: number
  minimum_valid_days: Record<string, number>
  available: boolean
  first_date: string | null
  latest_date: string | null
  valid_days: number
  sample_count: number
}

export interface MetricListResponse {
  daily_algorithm_version: string
  baseline_algorithm_version: string
  total: number
  items: MetricDefinition[]
}

export interface MetricPoint {
  local_date: string
  value: number | null
  value_mean: number | null
  value_median: number | null
  value_min: number | null
  value_max: number | null
  value_sum: number | null
  sample_count: number
  unit: string | null
  algorithm_version: string
  computed_at: string
}

export interface MetricSeriesResponse {
  metric: string
  label: string
  unit: string
  value_field: string
  window: string
  start_date: string
  end_date: string
  window_days: number
  calendar_days: number
  valid_days: number
  coverage_ratio: number
  sample_count: number
  minimum_valid_days: number
  sufficient: boolean
  daily_algorithm_version: string
  points: MetricPoint[]
}

export interface HealthBaseline {
  metric: string
  window: string
  window_start: string
  window_end: string
  window_days: number
  center_value: number | null
  dispersion_low: number | null
  dispersion_high: number | null
  unit: string | null
  sample_count: number
  valid_day_count: number
  minimum_valid_days: number
  sufficient: boolean
  algorithm_version: string
  computed_at: string
}

export interface MetricBaselineList {
  metric: string
  label: string
  unit: string
  items: HealthBaseline[]
}

export interface DailyValueStats {
  median: number | null
  mean: number | null
  q1: number | null
  q3: number | null
  min: number | null
  max: number | null
}

export interface PeriodEvidence {
  calendar_days: number
  valid_days: number
  raw_daily_rows?: number
  excluded_days?: number
  sample_count: number
  coverage_ratio: number
  daily_value?: DailyValueStats
  values?: Array<[string, number]>
}

export interface BaselineEvidence {
  window_start?: string
  window_end?: string
  window_days?: number
  valid_day_count: number | null
  sample_count: number | null
  center_value: number | null
  p25: number | null
  p75: number | null
  minimum_valid_days?: number
  sufficient: boolean
  algorithm_version?: string
}

export interface DeviationEvidence {
  value: number | null
  scale: number | null
  iqr_floor: number | null
  out_of_baseline_abs_z: number | null
  out_of_baseline: boolean
}

export interface TrendStatsEvidence {
  direction_change_z: number | null
  direction_change_z_threshold: number | null
  slope_per_day: number | null
  slope_over_window_z: number | null
  moving_average_7_current: number | null
  moving_average_7_reference: number | null
  consecutive_days_above_reference: number | null
  consecutive_days_below_reference: number | null
  sign_changes: number | null
  fluctuation: boolean
}

export interface TrendSufficiencyEvidence {
  sufficient: boolean
  reasons: string[]
  current_valid_days: number
  reference_valid_days: number
  minimum_valid_days: number
  baseline_valid_days: number
  baseline_minimum_valid_days: number
  current_coverage_ratio: number
}

export interface TrendEvidenceData {
  rule_version: string
  metric: string
  window: string
  period_start: string
  period_end: string
  reference_period_start: string
  reference_period_end: string
  baseline_period_start: string
  baseline_period_end: string
  unit: string
  direction: string
  target_low: number | null
  target_high: number | null
  direction_note: string
  current: PeriodEvidence
  reference: PeriodEvidence
  baseline: BaselineEvidence
  deviation: DeviationEvidence
  trend: TrendStatsEvidence
  data_sufficiency: TrendSufficiencyEvidence
  caveats: string[]
}

export interface AssessmentOut {
  id: number
  dimension: string
  metric: string | null
  period_start: string
  period_end: string
  current_period_value: number | null
  reference_period_value: number | null
  trend_label: string
  deviation: number | null
  data_sufficiency: string
  rule_version: string
  evidence_json: TrendEvidenceData
}

export interface TopChange {
  metric: string
  label: string
  deviation: number | null
  current_period_value: number | null
  reference_period_value: number | null
  unit: string | null
}

export interface MetricAssessmentSummary {
  metric: string
  dimension: string | null
  label: string
  data_sufficiency: string
  deviation: number | null
  current_period_value: number | null
  reference_period_value: number | null
  unit: string | null
}

export interface DimensionSummary {
  dimension: string
  label: string
  trend_label: string
  status: string
  status_label: string
  data_sufficiency: string
  summary: string
  label_counts: Record<string, number>
  attention_metrics: string[]
  insufficient_metrics: string[]
}

export interface DataQuality {
  total_metrics: number
  sufficient_metrics: number
  insufficient_metrics: number
  attention_metrics: number
  dimension_status_counts: Record<string, number>
  [key: string]: unknown
}

export interface AssessmentOverview {
  window: string
  period_start: string
  period_end: string
  rule_version: string
  overall_status: string
  overall_status_label: string
  overall_trend_label: string
  summary: string
  top_changes: TopChange[]
  dimensions: DimensionSummary[]
  metric_results: MetricAssessmentSummary[]
  data_quality: DataQuality
  caveats: string[]
}

export interface DimensionDetail {
  dimension: string
  label: string
  window: string
  period_start: string
  period_end: string
  trend_label: string
  status: string
  status_label: string
  data_sufficiency: string
  summary: string
  label_counts: Record<string, number>
  attention_metrics: string[]
  insufficient_metrics: string[]
  members: AssessmentOut[]
  evidence_json: Record<string, unknown>
}

export interface ImportBatch {
  id: number
  source_kind: string | null
  file_name: string | null
  file_sha256: string | null
  file_size_bytes: number | null
  started_at: string
  finished_at: string | null
  status: string
  records_seen: number
  records_inserted: number
  records_skipped_duplicate: number
  records_skipped_nested: number
  records_unsupported: number
  records_failed: number
  workouts_inserted: number
  activity_summaries_inserted: number
  error_summary: string | null
  summary_json: Record<string, unknown> | null
}

export interface ImportBatchList {
  items: ImportBatch[]
  total: number
  limit: number
  offset: number
}

export interface AiClaim {
  text: string
  evidence_ids: string[]
}

export interface AiAnswer {
  summary: AiClaim
  observations: AiClaim[]
  interpretation: AiClaim[]
  suggestions: AiClaim[]
  data_gaps: string[]
}

/** What the page is told about the AI configuration. Never the key itself:
    only whether one is set and its last four characters. */
export interface AiSettings {
  enabled: boolean
  base_url: string
  model: string
  has_key: boolean
  key_hint: string | null
  /** where the key in force comes from: the page, `.env`, or nowhere */
  key_source: 'page' | 'env' | 'none'
  configured: boolean
}

/** `api_key` left out keeps the key already stored; an empty string clears
    it; a value replaces it. */
export interface AiSettingsUpdate {
  enabled: boolean
  base_url: string
  model: string
  api_key?: string | null
}

/** Anything left out falls back to what is stored, so the test can run with
    the key already saved and not retyped. */
export interface AiSettingsTestRequest {
  base_url?: string | null
  model?: string | null
  api_key?: string | null
}

export interface AiSettingsTestResult {
  ok: boolean
  reply: string | null
  model: string | null
  latency_ms: number
  error_code: string | null
  error_message: string | null
}

export interface AiStatus {
  enabled: boolean
  configured: boolean
  model_id: string | null
  prompt_versions: Record<string, string>
  fallback_message: string
  privacy_notice: string
}

export interface AiToolCallAudit {
  round?: number
  origin?: string
  name?: string
  arguments?: unknown
  evidence_id?: string
  ok?: boolean
  error_code?: string
  [key: string]: unknown
}

export interface AiAudit {
  request_id?: string
  request_status?: string
  tool_calls?: AiToolCallAudit[]
  evidence?: Record<string, unknown>
  usage?: Record<string, unknown>
  validation?: Record<string, unknown>
  error_code?: string
  provider_code?: string | null
  finish_reasons?: string[]
  latency_ms?: number
  [key: string]: unknown
}

export interface HealthInsightSummary {
  id: number
  insight_type: string
  assessment_id: number | null
  metric: string | null
  period_start: string | null
  period_end: string | null
  text: string | null
  model_id: string | null
  prompt_version: string | null
  generated_at: string | null
  status: string
  error_message: string | null
}

export interface HealthInsightDetail extends HealthInsightSummary {
  structured_answer: AiAnswer | null
  evidence_json: AiAudit
}

export interface HealthInsightListResponse {
  items: HealthInsightSummary[]
  total: number
  limit: number
  offset: number
}

export interface AiChatResponse {
  insight_id: number
  text: string
  structured_answer: AiAnswer
  model_id: string | null
  prompt_version: string
  request_id: string | null
  usage: Record<string, unknown> | null
}

export type InsightGeneratePayload =
  | { kind: 'weekly_summary'; window?: '7' }
  | { kind: 'metric_trend'; metric: string; window?: TrendWindow }
