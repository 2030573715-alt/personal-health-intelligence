import { apiGet } from './client'
import type {
  MetricListResponse,
} from './types'

export function fetchMetrics(): Promise<MetricListResponse> {
  return apiGet<MetricListResponse>('/api/v1/metrics')
}
