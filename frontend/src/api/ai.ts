import { apiGet, apiPost } from './client'
import type {
  AiChatResponse,
  AiStatus,
  HealthInsightDetail,
  HealthInsightListResponse,
  InsightGeneratePayload,
} from './types'

export function fetchAiStatus(): Promise<AiStatus> {
  return apiGet<AiStatus>('/api/v1/ai/status')
}

export function fetchInsights(limit = 20, offset = 0): Promise<HealthInsightListResponse> {
  return apiGet<HealthInsightListResponse>('/api/v1/insights', { limit, offset })
}

export function fetchInsight(id: number): Promise<HealthInsightDetail> {
  return apiGet<HealthInsightDetail>(`/api/v1/insights/${id}`)
}

export function generateInsight(payload: InsightGeneratePayload): Promise<HealthInsightDetail> {
  return apiPost<HealthInsightDetail>('/api/v1/ai/insights/generate', payload)
}

export function askAi(question: string): Promise<AiChatResponse> {
  return apiPost<AiChatResponse>('/api/v1/ai/chat', { question })
}
