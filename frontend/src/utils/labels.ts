export type Tone = 'positive' | 'warning' | 'danger' | 'muted' | 'neutral'

const TREND_LABELS: Record<string, string> = {
  improving: '改善',
  stable: '稳定',
  declining: '下降',
  fluctuating: '波动',
  out_of_baseline: '超出个人基线',
  insufficient_data: '数据不足',
}

const TREND_TONES: Record<string, Tone> = {
  improving: 'positive',
  stable: 'positive',
  declining: 'warning',
  fluctuating: 'warning',
  out_of_baseline: 'danger',
  insufficient_data: 'muted',
}

const STATUS_LABELS: Record<string, string> = {
  stable: '稳定',
  attention: '值得关注',
  insufficient_data: '数据不足',
}

const STATUS_TONES: Record<string, Tone> = {
  stable: 'positive',
  attention: 'warning',
  insufficient_data: 'muted',
}

const SUFFICIENCY_LABELS: Record<string, string> = {
  sufficient: '数据充分',
  partial: '部分数据不足',
  insufficient: '数据不足',
  insufficient_data: '数据不足',
}

const SUFFICIENCY_TONES: Record<string, Tone> = {
  sufficient: 'positive',
  partial: 'warning',
  insufficient: 'muted',
  insufficient_data: 'muted',
}

const DIRECTION_LABELS: Record<string, string> = {
  higher_is_better: '较高方向通常更有利',
  lower_is_better: '较低方向通常更有利',
  toward_target: '对照目标范围',
  context_dependent: '需结合上下文',
}

const INSIGHT_TYPE_LABELS: Record<string, string> = {
  weekly_summary: 'AI 周报',
  metric_trend: '指标趋势解读',
  health_qa: '健康问答',
}

const INSIGHT_STATUS_LABELS: Record<string, string> = {
  success: '成功',
  failed: '失败',
  draft: '草稿',
  stale: '已过期',
}

const IMPORT_STATUS_LABELS: Record<string, string> = {
  completed: '已完成',
  failed: '失败',
  running: '处理中',
  pending: '等待处理',
}

const IMPORT_STATUS_TONES: Record<string, Tone> = {
  completed: 'positive',
  failed: 'danger',
  running: 'warning',
  pending: 'warning',
}

export function trendLabel(value: string): string {
  return TREND_LABELS[value] ?? value
}

export function trendTone(value: string): Tone {
  return TREND_TONES[value] ?? 'neutral'
}

export function statusLabel(value: string): string {
  return STATUS_LABELS[value] ?? value
}

export function statusTone(value: string): Tone {
  return STATUS_TONES[value] ?? 'neutral'
}

export function sufficiencyLabel(value: string): string {
  return SUFFICIENCY_LABELS[value] ?? value
}

export function sufficiencyTone(value: string): Tone {
  return SUFFICIENCY_TONES[value] ?? 'neutral'
}

export function directionLabel(value: string): string {
  return DIRECTION_LABELS[value] ?? value
}

export function insightTypeLabel(value: string): string {
  return INSIGHT_TYPE_LABELS[value] ?? value
}

export function insightStatusLabel(value: string): string {
  return INSIGHT_STATUS_LABELS[value] ?? value
}

export function importStatusLabel(value: string): string {
  return IMPORT_STATUS_LABELS[value] ?? value
}

export function importStatusTone(value: string): Tone {
  return IMPORT_STATUS_TONES[value] ?? 'neutral'
}
