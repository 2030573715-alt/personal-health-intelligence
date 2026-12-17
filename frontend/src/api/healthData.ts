import { apiGet } from './client'
import type {
  AssessmentOut,
  AssessmentOverview,
  DimensionCode,
  DimensionDetail,
  MetricBaselineList,
  MetricListResponse,
  MetricSeriesResponse,
  TrendWindow,
} from './types'

export function fetchMetrics(): Promise<MetricListResponse> {
  return apiGet<MetricListResponse>('/api/v1/metrics')
}

export function fetchOverview(window: TrendWindow): Promise<AssessmentOverview> {
  return apiGet<AssessmentOverview>('/api/v1/assessments/overview', { window })
}

export function fetchDimension(dimension: DimensionCode, window: TrendWindow): Promise<DimensionDetail> {
  return apiGet<DimensionDetail>(`/api/v1/assessments/${encodeURIComponent(dimension)}`, { window })
}

export function fetchSeries(metric: string, window: TrendWindow): Promise<MetricSeriesResponse> {
  return apiGet<MetricSeriesResponse>(
    `/api/v1/metrics/${encodeURIComponent(metric)}/series`,
    { window },
  )
}

export function fetchTrend(metric: string, window: TrendWindow): Promise<AssessmentOut> {
  return apiGet<AssessmentOut>(
    `/api/v1/metrics/${encodeURIComponent(metric)}/trend`,
    { window },
  )
}

export function fetchBaselines(metric: string): Promise<MetricBaselineList> {
  return apiGet<MetricBaselineList>(
    `/api/v1/metrics/${encodeURIComponent(metric)}/baselines`,
  )
}
