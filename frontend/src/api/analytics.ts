import { apiPost } from './client'

export interface AnalyticsRebuildResult {
  status: string
  elapsed_seconds: number
  daily_total_rows: number
  baseline_total_rows: number
  assessment_total_rows: number
  scoring: Record<string, unknown> | null
}

/** Recompute all derived analytics (daily metrics, baselines, assessments, V3 score). */
export function rebuildAnalytics(): Promise<AnalyticsRebuildResult> {
  return apiPost<AnalyticsRebuildResult>('/api/v1/analytics/rebuild', {})
}
