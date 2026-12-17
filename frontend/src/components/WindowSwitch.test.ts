import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import WindowSwitch from './WindowSwitch.vue'

describe('WindowSwitch', () => {
  it('renders the four real time windows and marks the active one', () => {
    const wrapper = mount(WindowSwitch, { props: { modelValue: '30' } })
    const buttons = wrapper.findAll('button')
    expect(buttons).toHaveLength(4)
    expect(buttons[1]?.attributes('aria-pressed')).toBe('true')
    expect(buttons[0]?.text()).toBe('7 天')
    expect(buttons[3]?.text()).toBe('365 天')
  })

  it('emits the selected window', async () => {
    const wrapper = mount(WindowSwitch, { props: { modelValue: '30' } })
    await wrapper.findAll('button')[2]?.trigger('click')
    expect(wrapper.emitted('update:modelValue')?.[0]).toEqual(['90'])
  })
})
