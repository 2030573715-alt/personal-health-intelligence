import { flushPromises, mount } from '@vue/test-utils'
import ElementPlus from 'element-plus'
import { afterEach, describe, expect, it, vi } from 'vitest'

import HealthStatus from './HealthStatus.vue'

const payload = {
  status: 'ok',
  service: 'Personal Health Intelligence',
  version: '0.1.0',
  environment: 'development',
  time: '2026-12-16T15:00:00Z',
}

function mountStatus() {
  return mount(HealthStatus, {
    global: {
      plugins: [ElementPlus],
    },
  })
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('HealthStatus', () => {
  it('shows the backend status after a successful request', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => payload,
      }),
    )

    const wrapper = mountStatus()
    await flushPromises()

    expect(wrapper.text()).toContain('服务正常')
    expect(wrapper.text()).toContain('Personal Health Intelligence')
    expect(wrapper.text()).toContain('0.1.0')
  })

  it('shows an error when the backend is unavailable', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockRejectedValue(new Error('network down')),
    )

    const wrapper = mountStatus()
    await flushPromises()

    expect(wrapper.text()).toContain('network down')
  })
})
