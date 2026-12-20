import { computed, ref } from 'vue'

import { isV3DimensionKey } from './v3Constants'

export interface RouteState {
  path: string
  query: Record<string, string>
}

export type RouteQuery = Record<string, string | number | null | undefined>

export function parseHash(hash: string): RouteState {
  const raw = hash.replace(/^#/, '') || '/dashboard'
  const [rawPath, queryPart = ''] = raw.split('?', 2)
  let path = rawPath || '/dashboard'
  if (!path.startsWith('/')) path = `/${path}`
  path = path.replace(/\/+$/, '') || '/'
  const query: Record<string, string> = {}
  new URLSearchParams(queryPart).forEach((value, key) => {
    query[key] = value
  })
  return { path, query }
}

export function buildHash(path: string, query: RouteQuery = {}): string {
  const normalizedPath = path.startsWith('/') ? path : `/${path}`
  const search = new URLSearchParams()
  for (const [key, value] of Object.entries(query)) {
    if (value === null || value === undefined || value === '') continue
    search.set(key, String(value))
  }
  const suffix = search.toString()
  return `#${normalizedPath}${suffix ? `?${suffix}` : ''}`
}

const currentHash = ref(typeof window === 'undefined' ? '' : window.location.hash)

/* Dimensions are no longer pages: they are picked on the ring. A bookmark or
   an old link to one still has to work, so the address is rewritten to Now
   with that dimension picked.

   This runs while the module loads, before the app mounts, so the first
   frame already renders Now rather than a 404 that is corrected a tick
   later. history.replaceState is used so Back leaves the app instead of
   bouncing through the retired address. */
function retireDimensionRoute(): void {
  const [path, query = ''] = window.location.hash.replace(/^#/, '').split('?', 2)
  const match = /^\/assessment\/([^/]+)\/?$/.exec(path ?? '')
  const key = match?.[1]
  if (!key || !isV3DimensionKey(key)) return
  const params = new URLSearchParams(query)
  params.set('dimension', key)
  const target = buildHash('/dashboard', Object.fromEntries(params))
  window.history.replaceState(null, '', target)
  currentHash.value = target
}

if (typeof window !== 'undefined') {
  window.addEventListener('hashchange', () => {
    currentHash.value = window.location.hash
    retireDimensionRoute()
  })
  retireDimensionRoute()
}

export function useRoute() {
  return computed(() => parseHash(currentHash.value))
}

export function navigate(path: string, query: RouteQuery = {}): void {
  if (typeof window === 'undefined') return
  const target = buildHash(path, query)
  if (window.location.hash === target) {
    currentHash.value = target
    return
  }
  window.location.hash = target
}

/* Same destination, but the current entry is rewritten instead of a new one
   being pushed: selecting a dimension changes what the page shows, not where
   the reader has been, so Back must not walk through every selection. */
export function replaceRoute(path: string, query: RouteQuery = {}): void {
  if (typeof window === 'undefined') return
  const target = buildHash(path, query)
  if (window.location.hash === target) {
    currentHash.value = target
    return
  }
  window.history.replaceState(null, '', target)
  currentHash.value = target
}
