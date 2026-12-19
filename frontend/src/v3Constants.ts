import type { V3DimensionKey, V3Window } from './api/v3'

export interface V3DimensionMeta {
  key: V3DimensionKey
  label: string
  short: string
  glyph: string
  description: string
}

export const V3_DIMENSIONS: readonly V3DimensionMeta[] = [
  { key: 'recovery', label: '基础生命体征与恢复', short: '恢复', glyph: '复', description: 'HRV、静息心率、呼吸、睡眠与腕温。' },
  { key: 'exercise', label: '运动与体能', short: '运动', glyph: '动', description: '去重步数、锻炼时长、活动能量与步行速度。' },
  { key: 'behavior', label: '日常行为与生活环境', short: '行为', glyph: '律', description: '作息规律性、站立行为与环境声音暴露。' },
  { key: 'stress', label: '心理与压力状态', short: '压力', glyph: '压', description: 'HRV、睡眠与活动信号的辅助推断，非直接心理测量。' },
]

export const V3_DIMENSION_BY_KEY = Object.fromEntries(
  V3_DIMENSIONS.map((item) => [item.key, item]),
) as Record<V3DimensionKey, V3DimensionMeta>

export function isV3DimensionKey(value: string): value is V3DimensionKey {
  return value in V3_DIMENSION_BY_KEY
}

export const V3_WINDOWS: readonly V3Window[] = ['7', '30', '90', '365', 'all']
export const V3_WINDOW_LABELS: Record<V3Window, string> = {
  '7': '7 天', '30': '30 天', '90': '90 天', '365': '365 天', all: '全部历史',
}

export function normalizeV3Window(value: string | null | undefined, fallback: V3Window = '90'): V3Window {
  return (V3_WINDOWS as readonly string[]).includes(value ?? '') ? (value as V3Window) : fallback
}

const EXCLUSION_LABELS: Record<string, string> = {
  display_only: '仅展示，不参与评分',
  display_only_rule_not_frozen: '阶段口径/公式未冻结，仅展示',
  display_only_daily_metric_not_frozen: '日指标口径未冻结，仅展示',
  display_only_rule_not_verified: '规则未通过校验，仅展示',
  display_only_sparse: '样本稀疏，仅展示',
  display_only_avoid_duplicate_weighting: '避免重复加权，仅展示',
  candidate_anchor_not_activated_v3_0_0: '候选锚点未启用，仅展示',
  subjective_checkins_disabled_by_default: '主观打卡默认关闭，未启用',
  no_valid_data: '当前窗口没有有效数据',
  insufficient_current_data: '当前窗口有效数据不足',
  insufficient_baseline_data: '个人基线有效数据不足',
  positive_days_below_minimum: '有效运动日不足',
  valid_weeks_below_minimum: '有效周数不足',
  source_factor_unavailable: '所需源因子数据不足',
  unsupported_method: '评分方式未支持',
}

export function exclusionLabel(reason: string | null | undefined): string {
  if (!reason) return '数据不足，未参与评分'
  return EXCLUSION_LABELS[reason] ?? '数据不足，未参与评分'
}

export function statusLabelV3(status: string): string {
  return status === 'sufficient' ? '完整评估' : status === 'partial' ? '部分数据不足' : status === 'insufficient_data' ? '数据不足' : status
}

export function ratingTone(rating: string | null | undefined): string {
  if (!rating) return 'muted'
  if (rating === '明显异常') return 'danger'
  if (rating === '不太理想' || rating === '一般') return 'warning'
  return 'positive'
}

export function methodLabel(method: string | null | undefined): string {
  const map: Record<string, string> = {
    clinical_anchor: '参考锚点', personal_baseline: '个人基线', inferred_composite: '辅助组合', display_only: '仅展示',
  }
  return map[method ?? ''] ?? method ?? ''
}

export function directionText(direction: string | null | undefined): string {
  const map: Record<string, string> = {
    higher_is_better: '越高方向相对有利', lower_is_better: '越低方向相对有利',
    toward_target: '对照参考目标区间', two_sided: '个人常态带（两端偏移都扣分）', context_dependent: '结合上下文观察',
  }
  return map[direction ?? ''] ?? direction ?? ''
}

export function dimensionForMetric(metric: string): { dimension: V3DimensionKey; factor: string } | null {
  const map: Record<string, [V3DimensionKey, string]> = {
    sleep_total: ['recovery', 'sleep_total'], hrv_sdnn: ['recovery', 'hrv_sdnn'],
    resting_heart_rate: ['recovery', 'resting_heart_rate'], respiratory_rate: ['recovery', 'respiratory_rate'],
    wrist_temperature: ['recovery', 'wrist_temperature'], oxygen_saturation: ['recovery', 'oxygen_saturation'],
    heart_rate: ['recovery', 'heart_rate'], steps: ['exercise', 'steps'], exercise_time: ['exercise', 'exercise_time'],
    workout_count: ['exercise', 'workout_count'], active_energy: ['exercise', 'active_energy'],
    walking_speed: ['exercise', 'walking_speed'], vo2max: ['exercise', 'vo2max'],
    stand_hours: ['behavior', 'stand_hours'], environmental_audio: ['behavior', 'environmental_audio'],
    headphone_audio: ['behavior', 'headphone_audio'],
  }
  const hit = map[metric]
  return hit ? { dimension: hit[0], factor: hit[1] } : null
}
