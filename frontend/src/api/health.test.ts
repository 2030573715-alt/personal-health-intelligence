import { afterEach, describe, expect, it, vi } from 'vitest'

import { buildHealthUrl, fetchHealth, HEALTH_URL } from './health'

const payload = {
  status: 'ok',
  service: 'Personal Health Intelligence',
  version: '0.1.0',
  environment: 'development',
  time: '2026-12-16T15:00:00Z',
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('health api', () => {
  it('builds the health endpoint URL', () => {
    expect(buildHealthUrl('')).toBe('/api/v1/system/health')
    expect(buildHealthUrl('http://127.0.0.1:8000/')).toBe(
      'http://127.0.0.1:8000/api/v1/system/health',
    )
  })

  it('fetches the backend health payload', async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => payload,
    })
    vi.stubGlobal('fetch', fetchMock)

    await expect(fetchHealth()).resolves.toEqual(payload)
    expect(fetchMock).toHaveBeenCalledWith(HEALTH_URL, {
      headers: { Accept: 'application/json' },
    })
  })

  it('throws when the backend is unavailable', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: false,
        status: 503,
        json: async () => ({}),
      }),
    )

    await expect(fetchHealth()).rejects.toThrow('HTTP 503')
  })
})
