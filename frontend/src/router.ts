import { computed, ref } from 'vue'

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

if (typeof window !== 'undefined') {
  window.addEventListener('hashchange', () => {
    currentHash.value = window.location.hash
  })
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
