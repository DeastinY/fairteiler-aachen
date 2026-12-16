import { mount, RouterLinkStub } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import FairteilerCard from '../src/components/FairteilerCard.vue'
import { availableFirst, hasUnavailable, isAvailable } from '../src/lib/beta'
import { makeFairteiler } from './fixtures'

const open = makeFairteiler({ id: 3465, name: 'Fairteiler „UNVERPACKT“' })
const closed = makeFairteiler({ id: 810, available: false })

describe('beta availability', () => {
  it('treats a missing flag as available (older cached data)', () => {
    expect(isAvailable(makeFairteiler())).toBe(true)
    expect(isAvailable(closed)).toBe(false)
  })

  it('moves unavailable Fairteiler to the end, keeping order otherwise', () => {
    const a = makeFairteiler({ id: 1 })
    const b = makeFairteiler({ id: 2 })
    expect(availableFirst([closed, a, b]).map((f) => f.id)).toEqual([1, 2, 810])
    expect(hasUnavailable([a, b])).toBe(false)
    expect(hasUnavailable([a, closed])).toBe(true)
    expect(hasUnavailable(null)).toBe(false)
  })

  it('greys out a card that is not part of the beta', () => {
    const mountCard = (f: typeof open) =>
      mount(FairteilerCard, {
        props: { fairteiler: f },
        global: { stubs: { RouterLink: RouterLinkStub } },
      })
    const greyed = mountCard(closed)
    expect(greyed.find('[data-test="unavailable"]').exists()).toBe(true)
    expect(greyed.text()).toContain('Bald dabei')
    expect(greyed.text()).toContain('Noch nicht dabei')
    const normal = mountCard(open)
    expect(normal.find('[data-test="unavailable"]').exists()).toBe(false)
    expect(normal.text()).not.toContain('Bald dabei')
  })
})
