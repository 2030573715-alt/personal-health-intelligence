import type { DimensionCode, TrendWindow } from './api/types'

export const WINDOWS: readonly TrendWindow[] = ['7', '30', '90', '365']
export const WINDOW_LABELS: Record<TrendWindow, string> = {
  '7': '7 天',
  '30': '30 天',
  '90': '90 天',
  '365': '365 天',
}

export function normalizeWindow(value: string | null | undefined): TrendWindow {
  return (WINDOWS as readonly string[]).includes(value ?? '') ? (value as TrendWindow) : '30'
}

export interface DimensionMeta {
  code: DimensionCode
  label: string
  shortLabel: string
  glyph: string
  description: string
}

export const DIMENSIONS: readonly DimensionMeta[] = [
  {
    code: 'heart',
    label: '心脏与心率',
    shortLabel: '心脏与心率',
    glyph: '心',
    description: '心率、静息心率与 HRV 的个人基线趋势。',
  },
  {
    code: 'sleep',
    label: '睡眠与恢复',
    shortLabel: '睡眠与恢复',
    glyph: '眠',
    description: '睡眠总时长、睡眠阶段与恢复相关指标。',
  },
  {
    code: 'fitness',
    label: '运动与体能',
    shortLabel: '运动与体能',
    glyph: '体',
    description: '最大摄氧量、运动时长、次数、距离和锻炼时间。',
  },
  {
    code: 'activity',
    label: '日常活动',
    shortLabel: '日常活动',
    glyph: '动',
    description: '步数、活动能量、站立小时与步行速度。',
  },
  {
    code: 'vitality',
    label: '身体状态与活力',
    shortLabel: '身体状态与活力',
    glyph: '活',
    description: '血氧、呼吸频率、腕温、环境音量与睡眠呼吸相关指标。',
  },
]

export const DIMENSION_BY_CODE = Object.fromEntries(
  DIMENSIONS.map((item) => [item.code, item]),
) as Record<DimensionCode, DimensionMeta>

export const DIMENSION_METRIC_KEYS: Record<DimensionCode, readonly string[]> = {
  heart: ['heart_rate', 'resting_heart_rate', 'hrv_sdnn'],
  sleep: ['sleep_total', 'sleep_core', 'sleep_deep', 'sleep_rem', 'sleep_awake', 'sleep_inbed'],
  fitness: ['vo2max', 'workout_count', 'workout_duration', 'workout_distance', 'exercise_time'],
  activity: ['steps', 'active_energy', 'stand_hours', 'walking_speed'],
  vitality: [
    'oxygen_saturation', 'respiratory_rate', 'wrist_temperature',
    'sleeping_breathing_disturbances', 'environmental_audio', 'headphone_audio',
  ],
}

export function isDimensionCode(value: string): value is DimensionCode {
  return value in DIMENSION_BY_CODE
}

export function dimensionMeta(value: string): DimensionMeta | null {
  return isDimensionCode(value) ? DIMENSION_BY_CODE[value] : null
}

const METRIC_DIMENSION = new Map<string, DimensionCode>()
for (const [dimension, metrics] of Object.entries(DIMENSION_METRIC_KEYS) as Array<[DimensionCode, readonly string[]]>) {
  for (const metric of metrics) METRIC_DIMENSION.set(metric, dimension)
}

export function dimensionForMetric(metric: string): DimensionCode | null {
  return METRIC_DIMENSION.get(metric) ?? null
}
