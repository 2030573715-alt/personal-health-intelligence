import { apiGet, apiPost, apiPut } from './client'
import type {
  AiChatResponse,
  AiSettings,
  AiSettingsTestRequest,
  AiSettingsTestResult,
  AiSettingsUpdate,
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

export function fetchAiSettings(): Promise<AiSettings> {
  return apiGet<AiSettings>('/api/v1/ai/settings')
}

export function saveAiSettings(payload: AiSettingsUpdate): Promise<AiSettings> {
  return apiPut<AiSettings>('/api/v1/ai/settings', payload)
}

/** Calls the model for real with what is in the form and brings back what it
    answered. No health data is sent: the whole message is a connectivity ping. */
export function testAiSettings(payload: AiSettingsTestRequest): Promise<AiSettingsTestResult> {
  return apiPost<AiSettingsTestResult>('/api/v1/ai/settings/test', payload)
}
