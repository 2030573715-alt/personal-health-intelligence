import { apiGet } from './client'

export type V3DimensionKey = 'recovery' | 'exercise' | 'behavior' | 'stress'
export type V3Window = '7' | '30' | '90' | '365' | 'all'

export interface V3Evaluation {
  run_id: number
  evaluation_date: string
  period_start: string
  period_end: string
  algorithm_version: string
  rule_version: string
  overall_score: number | null
  overall_rating: string | null
  overall_status: string
  valid_dimension_count: number
  valid_dimension_weight: number
  data_coverage: number | null
  headline_base: string
  created_at: string
  missing_dimensions: string[]
  caveats: string[]
}

export interface V3MissingFactor {
  factor_key: string
  name: string
  exclusion_reason: string | null
}

export interface V3Dimension {
  dimension_key: V3DimensionKey
  label: string
  short_label: string
  description: string
  weight: number
  score: number | null
  rating: string | null
  status: string
  factor_weight_coverage: number
  data_coverage: number
  valid_factor_count: number
  missing_factor_count: number
  summary: string
  missing_factors?: V3MissingFactor[]
  caveats?: string[]
}

export interface V3Baseline {
  window_start?: string | null
  window_end?: string | null
  window_days?: number
  valid_days?: number
  center?: number | null
  scale?: number | null
  sufficient?: boolean
  fallback_used?: boolean
  [key: string]: unknown
}

export interface V3Factor {
  factor_key: string
  factor_name: string
  dimension_key: V3DimensionKey
  weight: number
  unit: string | null
  method: string
  direction: string
  metric: string | null
  value_source: string | null
  sources: string[] | null
  score: number | null
  rating: string | null
  current_value: number | null
  baseline: V3Baseline
  anchors: Record<string, unknown>
  coverage: { valid_days?: number; expected_days?: number; ratio?: number; [key: string]: unknown }
  comparison: { delta?: number; delta_percent?: number | null; direction?: string } | null
  included_in_dimension: boolean
  exclusion_reason: string | null
  explanation_code: string | null
  explanation: { summary?: string; basis?: string; [key: string]: unknown }
  basis: string
  rule_version: string
  algorithm_version: string
}

export interface V3Overview {
  evaluation: V3Evaluation
  dimensions: V3Dimension[]
}

export interface V3DimensionDetail {
  evaluation: V3Evaluation
  dimension: V3Dimension
  factors: V3Factor[]
  caveats: string[]
}

export interface V3FactorDetail extends V3DimensionDetail {
  factor: V3Factor
}

export interface V3Highlight {
  metric: string
  metric_label: string
  trend_label: string
  trend_label_cn: string
  window: string
  period_start: string
  period_end: string
  current_value: number | null
  reference_value: number | null
  difference: number | null
  difference_percent: number | null
  unit: string | null
  deviation: number | null
  direction: string | null
  coverage: { valid_days: number; calendar_days: number; ratio: number }
  consecutive_days: number
  consecutive_basis: string
  why: string
  attention: boolean
}

export interface V3HighlightsResponse { window: string; items: V3Highlight[] }

export interface V3CurrentStatus {
  evaluation: V3Evaluation
  headline: string
  dimensions: V3Dimension[]
  top_changes: V3Highlight[]
  data_notice: {
    data_through: string
    data_start: string | null
    latest_import_at: string | null
    latest_import_id: number | null
    latest_import_file: string | null
    device_summary: string
    algorithm_version: string
    rule_version: string
    evaluation_date: string
    missing_dimensions: string[]
    caveats: string[]
    grading_note: string
  }
}

export interface V3SparkPoint { date: string; value: number }
export interface V3LongevityCard {
  metric: string
  label: string
  unit: string
  unit_label: string
  is_core: boolean
  sparse: boolean
  category: string
  category_label: string
  current_value: number | null
  reference_value: number | null
  difference: number | null
  difference_percent: number | null
  trend_label: string | null
  trend_summary: string
  sparkline: V3SparkPoint[]
  coverage_ratio: number
  valid_days: number
  calendar_days: number
  minimum_valid_days: number
  sample_count: number
  sufficient: boolean
  period_start: string | null
  period_end: string | null
}

export interface V3LongevityGroup { key: string; label: string; cards: V3LongevityCard[] }
export interface V3AnnualTrend {
  metric: string
  label: string
  year: number
  statistic: string
  value: number
  median: number
  valid_days: number
  range_start: string
  range_end: string
  is_complete: boolean
  unit: string
}
export interface V3Longevity {
  window: V3Window
  evaluation_date: string
  algorithm_version: string
  rule_version: string
  groups: V3LongevityGroup[]
  annual_trends: V3AnnualTrend[]
  annual_notes: string[]
  device_note: string
}

export interface V3CoverageItem {
  metric: string
  label: string
  unit: string
  is_core: boolean
  sparse: boolean
  first_date: string | null
  latest_date: string | null
  total_valid_days: number
  recent_valid_days: number
  recent_window_days: number
  recent_coverage_ratio: number
  minimum_valid_days: number
  sufficient: boolean
}
export interface V3Coverage {
  as_of: string
  window_days: number
  algorithm_version: string
  rule_version: string
  items: V3CoverageItem[]
}

export interface V3DeviceSource {
  source_name: string | null
  device_name: string | null
  hardware: string | null
  kind: string
  record_count: number
  first_date: string
  last_date: string
}
export interface V3DeviceTransition {
  kind: string
  from: string
  to: string
  from_last_date: string
  to_first_date: string
  overlap_start: string | null
  overlap_end: string | null
  note: string
}
export interface V3Comparability {
  metric: string
  status: string
  first_date: string | null
  note: string
}
export interface V3Devices {
  sources: V3DeviceSource[]
  watch_transitions: V3DeviceTransition[]
  comparability: V3Comparability[]
  watch_device_handover_note: string
}

export function fetchV3CurrentStatus(): Promise<V3CurrentStatus> {
  return apiGet<V3CurrentStatus>('/api/v1/v3/dashboard/current-status')
}

export function fetchV3Highlights(window: string = '90'): Promise<V3HighlightsResponse> {
  return apiGet<V3HighlightsResponse>('/api/v1/v3/insights/highlights', { window })
}

export function fetchV3Overview(): Promise<V3Overview> {
  return apiGet<V3Overview>('/api/v1/v3/assessments/overview')
}

export function fetchV3Dimension(dimension: V3DimensionKey): Promise<V3DimensionDetail> {
  return apiGet<V3DimensionDetail>(`/api/v1/v3/assessments/${encodeURIComponent(dimension)}`)
}

export function fetchV3Factor(dimension: string, factor: string): Promise<V3FactorDetail> {
  return apiGet<V3FactorDetail>(`/api/v1/v3/assessments/${encodeURIComponent(dimension)}/factors/${encodeURIComponent(factor)}`)
}

export function fetchV3Longevity(window: V3Window = '90'): Promise<V3Longevity> {
  return apiGet<V3Longevity>('/api/v1/v3/longevity/cards', { window })
}

export function fetchV3Coverage(): Promise<V3Coverage> {
  return apiGet<V3Coverage>('/api/v1/v3/health-record/coverage')
}

export function fetchV3Devices(): Promise<V3Devices> {
  return apiGet<V3Devices>('/api/v1/v3/health-record/devices')
}
