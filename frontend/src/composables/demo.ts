import { ref } from 'vue'
import { apiUrl } from '../lib/apiBase'

/**
 * Demo mode is decided by the server (FAIRTEILER_DEMO=1 → /api/health says
 * demo: true), so switching it on or off never needs a frontend rebuild.
 */
export const demoMode = ref(false)

export function applyDemoMode(on: boolean): void {
  demoMode.value = on
  if (typeof document !== 'undefined') {
    document.documentElement.classList.toggle('demo-mode', on)
  }
}

export async function loadDemoMode(fetcher: typeof fetch = fetch): Promise<boolean> {
  try {
    const response = await fetcher(apiUrl('/api/health'), { cache: 'no-store' })
    if (!response.ok) return demoMode.value
    const body = (await response.json()) as { demo?: unknown }
    applyDemoMode(body.demo === true)
  } catch {
    // offline or no backend: keep whatever we knew
  }
  return demoMode.value
}
