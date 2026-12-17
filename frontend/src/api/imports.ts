import { apiGet, apiUpload } from './client'
import type { ImportBatch, ImportBatchList } from './types'

export function fetchImports(limit = 30, offset = 0): Promise<ImportBatchList> {
  return apiGet<ImportBatchList>('/api/v1/imports', { limit, offset })
}

export function uploadAppleHealth(file: File): Promise<ImportBatch> {
  const formData = new FormData()
  formData.append('file', file, file.name)
  return apiUpload<ImportBatch>('/api/v1/imports/apple-health', formData)
}
