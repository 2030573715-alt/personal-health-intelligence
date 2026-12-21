import { ref, watch, type Ref } from 'vue'

import { asApiError, type ApiError } from '../api/client'
import { fetchV3Dimension, type V3DimensionDetail, type V3DimensionKey } from '../api/v3'

/* ══ Dimension detail, fetched once ═══════════════════════════════════════
   The detail panel beside the ring and the factor cards under it show the
   same payload, so they share one request per dimension per visit: the
   second reader is served from the cache, and two readers that ask at once
   share the request in flight.

   Nothing here transforms the payload. Scores, ratings and weights are shown
   as the backend stored them. */

const cache = new Map<V3DimensionKey, V3DimensionDetail>()
const inflight = new Map<V3DimensionKey, Promise<V3DimensionDetail>>()

function load(key: V3DimensionKey): Promise<V3DimensionDetail> {
  const cached = cache.get(key)
  if (cached) return Promise.resolve(cached)
  const pending = inflight.get(key)
  if (pending) return pending
  const request = fetchV3Dimension(key)
    .then((data) => {
      cache.set(key, data)
      inflight.delete(key)
      return data
    })
    .catch((error) => {
      inflight.delete(key)
      throw error
    })
  inflight.set(key, request)
  return request
}

export interface DimensionDetailState {
  detail: Ref<V3DimensionDetail | null>
  loading: Ref<boolean>
  error: Ref<ApiError | null>
}

export function useDimensionDetail(key: Ref<V3DimensionKey | null>): DimensionDetailState {
  const detail = ref<V3DimensionDetail | null>(null)
  const loading = ref(false)
  const error = ref<ApiError | null>(null)
  let sequence = 0

  watch(
    key,
    (next) => {
      if (next === null) {
        detail.value = null
        error.value = null
        loading.value = false
        return
      }
      const requestId = ++sequence
      const cached = cache.get(next)
      if (cached) {
        detail.value = cached
        error.value = null
        loading.value = false
        return
      }
      loading.value = true
      error.value = null
      void load(next)
        .then((data) => {
          if (requestId !== sequence) return
          detail.value = data
        })
        .catch((caught) => {
          if (requestId !== sequence) return
          error.value = asApiError(caught)
          detail.value = null
        })
        .finally(() => {
          if (requestId === sequence) loading.value = false
        })
    },
    { immediate: true },
  )

  return { detail, loading, error }
}

/** Test helper: forget everything fetched so far. */
export function resetDimensionCache(): void {
  cache.clear()
  inflight.clear()
}
