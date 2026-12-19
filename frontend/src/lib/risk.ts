import type { Cause, Level } from '../api/types'

export const LEVEL_LABEL: Record<Level, string> = {
  low: 'Low',
  moderate: 'Moderate',
  high: 'High',
  severe: 'Severe',
  no_travel: 'No travel',
  unknown: 'Unknown',
}

export const LEVEL_COLOR: Record<Level, string> = {
  low: '#2f8f6b',
  moderate: '#e0b100',
  high: '#e8590c',
  severe: '#c92a2a',
  no_travel: '#6a1b9a',
  unknown: '#8a938e',
}

export const CAUSE_LABEL: Record<Cause, string | null> = {
  wind: 'wind',
  rain: 'rain',
  snow: 'snow',
  load_rule: 'load rule',
  none: null,
}

export const RISK_ORDER = ['low', 'moderate', 'high', 'severe', 'no_travel'] as const

/** A forecast gust below the wind speed says nothing, so only a larger one is returned. */
export function gustAbove(windMph: number | null, gustMph: number | null): number | null {
  if (windMph === null || gustMph === null) return null
  return gustMph > windMph ? gustMph : null
}
