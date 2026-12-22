export type QueryValue = string | number | boolean | null | undefined

export class ApiError extends Error {
  status: number
  code: string
  details: Record<string, unknown>

  constructor(
    status: number,
    message: string,
    code = 'http_error',
    details: Record<string, unknown> = {},
  ) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.details = details
  }

  get isPermissionError(): boolean {
    return this.status === 401 || this.status === 403
  }
}

function baseUrl(): string {
  return (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/+$/, '')
}

export function buildApiUrl(path: string, query: Record<string, QueryValue> = {}): string {
  const normalizedPath = path.startsWith('/') ? path : `/${path}`
  const search = new URLSearchParams()
  for (const [key, value] of Object.entries(query)) {
    if (value === null || value === undefined || value === '') continue
    search.set(key, String(value))
  }
  const suffix = search.toString()
  return `${baseUrl()}${normalizedPath}${suffix ? `?${suffix}` : ''}`
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function errorFromPayload(payload: unknown, status: number): ApiError {
  let message = `请求失败（HTTP ${status}）`
  let code = 'http_error'
  let details: Record<string, unknown> = {}

  if (isRecord(payload)) {
    if (isRecord(payload.error)) {
      code = typeof payload.error.code === 'string' ? payload.error.code : code
      message = typeof payload.error.message === 'string' ? payload.error.message : message
      details = isRecord(payload.error.details) ? payload.error.details : details
    } else if (typeof payload.detail === 'string') {
      message = payload.detail
    } else if (Array.isArray(payload.detail)) {
      code = 'validation_error'
      const messages = payload.detail
        .map((item) => (isRecord(item) && typeof item.msg === 'string' ? item.msg : null))
        .filter((item): item is string => item !== null)
      if (messages.length) message = messages.join('；')
    }
  }
  return new ApiError(status, message, code, details)
}

type ApiRequestInit = Omit<RequestInit, 'headers'> & { headers?: Record<string, string> }

export async function apiRequest<T>(url: string, init: ApiRequestInit = {}): Promise<T> {
  let response: Response
  try {
    response = await fetch(url, {
      ...init,
      headers: { Accept: 'application/json', ...(init.headers ?? {}) },
    })
  } catch {
    throw new ApiError(0, '无法连接后端，请确认 API 服务已启动。', 'network_error')
  }

  let payload: unknown = null
  try {
    payload = await response.json()
  } catch {
    payload = null
  }
  if (!response.ok) {
    throw errorFromPayload(payload, response.status)
  }
  return payload as T
}

export function apiGet<T>(
  path: string,
  query: Record<string, QueryValue> = {},
): Promise<T> {
  return apiRequest<T>(buildApiUrl(path, query), { method: 'GET' })
}

export function apiPost<T>(path: string, body: unknown): Promise<T> {
  return apiRequest<T>(buildApiUrl(path), {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
}

export function apiPut<T>(path: string, body: unknown): Promise<T> {
  return apiRequest<T>(buildApiUrl(path), {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
}

export function apiUpload<T>(path: string, formData: FormData): Promise<T> {
  return apiRequest<T>(buildApiUrl(path), { method: 'POST', body: formData })
}


export function asApiError(error: unknown): ApiError {
  if (error instanceof ApiError) return error
  return new ApiError(0, error instanceof Error ? error.message : '发生未知错误。', 'unknown_error')
}
