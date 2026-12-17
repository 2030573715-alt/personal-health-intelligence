import { afterEach, describe, expect, it, vi } from 'vitest'

import { ApiError, apiGet, apiPost, apiUpload, asApiError, buildApiUrl } from './client'

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('api client', () => {
  it('builds relative API URLs and serializes query values', () => {
    expect(buildApiUrl('/api/v1/metrics')).toBe('/api/v1/metrics')
    expect(buildApiUrl('api/v1/metrics', { window: '30', page: 0, empty: '', missing: undefined }))
      .toBe('/api/v1/metrics?window=30&page=0')
  })

  it('fetches JSON with Accept header', async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({ total: 24 }),
    })
    vi.stubGlobal('fetch', fetchMock)

    await expect(apiGet('/api/v1/metrics', { limit: 10 })).resolves.toEqual({ total: 24 })
    expect(fetchMock).toHaveBeenCalledWith('/api/v1/metrics?limit=10', {
      method: 'GET',
      headers: { Accept: 'application/json' },
    })
  })

  it('posts JSON and preserves backend validation details', async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: false,
      status: 422,
      json: async () => ({
        error: {
          code: 'invalid_ai_request',
          message: '周报固定使用 7 天窗口。',
          details: { fallback: '仍可使用非 AI 功能', audit_insight_id: 9 },
        },
      }),
    })
    vi.stubGlobal('fetch', fetchMock)

    const caught = await apiPost('/api/v1/ai/insights/generate', { kind: 'weekly_summary' })
      .then(() => null)
      .catch((error: unknown) => error)
    expect(caught).toBeInstanceOf(ApiError)
    const apiError = caught as ApiError
    expect(apiError.status).toBe(422)
    expect(apiError.code).toBe('invalid_ai_request')
    expect(apiError.message).toBe('周报固定使用 7 天窗口。')
    expect(apiError.details.audit_insight_id).toBe(9)
    expect(fetchMock).toHaveBeenCalledWith('/api/v1/ai/insights/generate', {
      method: 'POST',
      headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
      body: JSON.stringify({ kind: 'weekly_summary' }),
    })
  })

  it('identifies permission errors', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({
      ok: false,
      status: 403,
      json: async () => ({ detail: 'Not allowed' }),
    }))
    await expect(apiGet('/api/v1/imports')).rejects.toMatchObject({
      status: 403,
      message: 'Not allowed',
      isPermissionError: true,
    })
  })

  it('maps network failures to a safe ApiError', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))
    await expect(apiGet('/api/v1/metrics')).rejects.toMatchObject({
      status: 0,
      code: 'network_error',
    })
  })

  it('uploads FormData without manually setting Content-Type', async () => {
    const formData = new FormData()
    formData.append('note', 'x')
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      status: 201,
      json: async () => ({ id: 12 }),
    })
    vi.stubGlobal('fetch', fetchMock)
    await expect(apiUpload('/api/v1/imports/apple-health', formData)).resolves.toEqual({ id: 12 })
    expect(fetchMock).toHaveBeenCalledWith('/api/v1/imports/apple-health', {
      method: 'POST',
      body: formData,
      headers: { Accept: 'application/json' },
    })
  })

  it('normalizes arbitrary thrown values', () => {
    const original = new ApiError(503, 'busy', 'ai_model_busy')
    expect(asApiError(original)).toBe(original)
    expect(asApiError(new Error('bad'))).toMatchObject({ code: 'unknown_error', message: 'bad' })
  })
})
