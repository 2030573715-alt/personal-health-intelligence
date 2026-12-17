import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import { ApiError } from '../api/client'
import StatePanel from './StatePanel.vue'

describe('StatePanel', () => {
  it('renders a dedicated no-permission state for 401/403 errors', () => {
    const wrapper = mount(StatePanel, {
      props: { kind: 'error', error: new ApiError(403, 'Not allowed', 'forbidden') },
    })
    expect(wrapper.text()).toContain('无权访问此数据')
    expect(wrapper.text()).toContain('HTTP 401/403')
  })

  it('renders loading without an action button', () => {
    const wrapper = mount(StatePanel, {
      props: { kind: 'loading', actionLabel: '重试' },
    })
    expect(wrapper.text()).toContain('正在加载数据')
    expect(wrapper.find('button').exists()).toBe(false)
  })

  it('offers retry on an error state', async () => {
    const wrapper = mount(StatePanel, {
      props: { kind: 'error', message: 'upstream busy', actionLabel: '重试' },
    })
    expect(wrapper.text()).toContain('upstream busy')
    await wrapper.find('button').trigger('click')
    expect(wrapper.emitted('retry')).toHaveLength(1)
  })
})
