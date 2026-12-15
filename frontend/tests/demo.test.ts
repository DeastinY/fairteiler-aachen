import { mount } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'
import DemoBanner from '../src/components/DemoBanner.vue'
import { applyDemoMode, demoMode, loadDemoMode } from '../src/composables/demo'

function fakeFetch(body: unknown, ok = true) {
  return vi.fn(async () => ({ ok, json: async () => body })) as unknown as typeof fetch
}

afterEach(() => applyDemoMode(false))

describe('demo mode', () => {
  it('turns on when the server says so and marks the root element', async () => {
    expect(await loadDemoMode(fakeFetch({ status: 'ok', demo: true }))).toBe(true)
    expect(demoMode.value).toBe(true)
    expect(document.documentElement.classList.contains('demo-mode')).toBe(true)
  })

  it('stays off for a normal server', async () => {
    expect(await loadDemoMode(fakeFetch({ status: 'ok', demo: false }))).toBe(false)
    expect(document.documentElement.classList.contains('demo-mode')).toBe(false)
  })

  it('keeps the last known value when offline', async () => {
    applyDemoMode(true)
    const failing = vi.fn(async () => {
      throw new TypeError('offline')
    }) as unknown as typeof fetch
    expect(await loadDemoMode(failing)).toBe(true)
  })

  it('renders a visible disclaimer', () => {
    const wrapper = mount(DemoBanner)
    expect(wrapper.attributes('role')).toBe('note')
    expect(wrapper.text()).toContain('DEMO')
    expect(wrapper.text()).toMatch(/erfunden/)
  })
})
