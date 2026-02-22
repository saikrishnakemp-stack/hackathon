export const DASHBOARD_REFRESH_EVENT = 'dashboard:refresh'

export function emitDashboardRefresh() {
  if (typeof window !== 'undefined') {
    window.dispatchEvent(new Event(DASHBOARD_REFRESH_EVENT))
  }
}

export function subscribeDashboardRefresh(handler: () => void) {
  if (typeof window === 'undefined') return () => {}
  window.addEventListener(DASHBOARD_REFRESH_EVENT, handler)
  return () => window.removeEventListener(DASHBOARD_REFRESH_EVENT, handler)
}
