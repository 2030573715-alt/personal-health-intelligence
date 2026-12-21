import {
  Activity,
  BedDouble,
  Droplets,
  Dumbbell,
  Ear,
  Flame,
  Footprints,
  Gauge,
  Heart,
  HeartPulse,
  Hourglass,
  Moon,
  Move,
  PersonStanding,
  Route,
  Thermometer,
  Timer,
  Volume2,
  Waves,
  Wind,
  type LucideIcon,
} from 'lucide-vue-next'

/* One glyph per metric, the same wherever the metric appears: the change
   cards on Now, and later the trend cards. A metric without a glyph of its
   own gets the generic one rather than a blank space. */

const ICONS: Record<string, LucideIcon> = {
  heart_rate: HeartPulse,
  resting_heart_rate: Heart,
  hrv_sdnn: Activity,
  sleep_total: Moon,
  sleep_core: BedDouble,
  sleep_deep: BedDouble,
  sleep_rem: BedDouble,
  sleep_awake: BedDouble,
  sleep_inbed: BedDouble,
  sleeping_breathing_disturbances: Waves,
  steps: Footprints,
  active_energy: Flame,
  exercise_time: Timer,
  workout_count: Dumbbell,
  workout_duration: Hourglass,
  workout_distance: Route,
  vo2max: Gauge,
  oxygen_saturation: Droplets,
  stand_hours: PersonStanding,
  respiratory_rate: Wind,
  walking_speed: Move,
  environmental_audio: Volume2,
  headphone_audio: Ear,
  wrist_temperature: Thermometer,
}

export function metricIcon(metric: string | null | undefined): LucideIcon {
  return (metric ? ICONS[metric] : undefined) ?? Activity
}
