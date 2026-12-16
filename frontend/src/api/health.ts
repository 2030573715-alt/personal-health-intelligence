export interface HealthResponse {
  status: string
  service: string
  version: string
  environment: string
  time: string
}

export function buildHealthUrl(baseUrl: string): string {
  return `${baseUrl.replace(/\/+$/, '')}/api/v1/system/health`
}

export const HEALTH_URL = buildHealthUrl(import.meta.env.VITE_API_BASE_URL ?? '')

export async function fetchHealth(): Promise<HealthResponse> {
  const response = await fetch(HEALTH_URL, {
    headers: { Accept: 'application/json' },
  })
  if (!response.ok) {
    throw new Error(`后端健康检查失败（HTTP ${response.status}）`)
  }
  return (await response.json()) as HealthResponse
}
