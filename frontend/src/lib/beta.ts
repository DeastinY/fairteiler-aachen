import type { FairteilerListItem } from '../types'

/**
 * Beta phase: the server marks Fairteiler that don't take part yet with
 * available: false. Missing flag (older cached data) means available.
 */
/** Pin and dot color for Fairteiler that don't take part yet. */
export const UNAVAILABLE_COLOR = '#b4b2a8'

export function isAvailable(item: Pick<FairteilerListItem, 'available'>): boolean {
  return item.available !== false
}

/** Same order, but every unavailable Fairteiler moves to the end. */
export function availableFirst<T extends Pick<FairteilerListItem, 'available'>>(items: T[]): T[] {
  return [...items.filter(isAvailable), ...items.filter((item) => !isAvailable(item))]
}

export function hasUnavailable(items: Pick<FairteilerListItem, 'available'>[] | null): boolean {
  return !!items && items.some((item) => !isAvailable(item))
}
