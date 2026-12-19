import { z } from 'zod'
import { decodeBase64 } from '../lib/heatmap'

export const placeSchema = z.object({
  label: z.string(),
  lat: z.number(),
  lon: z.number(),
})

const levelSchema = z.enum(['low', 'moderate', 'high', 'severe', 'no_travel', 'unknown'])

const causeSchema = z.enum(['wind', 'rain', 'snow', 'load_rule', 'none'])

const checkpointSchema = z.object({
  index: z.number(),
  mile: z.number(),
  lat: z.number(),
  lon: z.number(),
  eta: z.iso.datetime(),
  wind_mph: z.number().nullable(),
  gust_mph: z.number().nullable(),
  rain_in_hr: z.number().nullable(),
  snow_in_hr: z.number().nullable(),
  level: levelSchema,
  cause: causeSchema,
})

const segmentSchema = z.object({
  from_mi: z.number(),
  to_mi: z.number(),
  level: levelSchema,
})

const routeSchema = z.object({
  id: z.string(),
  label: z.string(),
  rank: z.number(),
  status: z.enum(['ok', 'no_travel']),
  distance_mi: z.number(),
  duration_s: z.number(),
  arrive_at: z.iso.datetime(),
  geometry: z.array(z.tuple([z.number(), z.number()])),
  miles_by_level: z.record(levelSchema, z.number()),
  avg_risk: z.number().nullable(),
  worst_level: levelSchema,
  segments: z.array(segmentSchema).min(1),
  checkpoints: z.array(checkpointSchema),
})

const heatmapSchema = z
  .object({
    start: z.iso.datetime(),
    hours: z.number().int().positive(),
    cell_deg: z.number().positive(),
    cells: z.array(z.tuple([z.number(), z.number()])),
    risk: z.base64().transform(decodeBase64),
  })
  .refine((heatmap) => heatmap.risk.length === heatmap.cells.length * heatmap.hours)

const warningSchema = z.object({
  code: z.enum(['few_routes', 'no_travel', 'forecast_gap', 'weather_limit']),
  message: z.string(),
})

export const planSchema = z.object({
  depart_at: z.iso.datetime(),
  recommended_route_id: z.string().nullable(),
  recommendation_reason: z.string().nullable(),
  warnings: z.array(warningSchema),
  routes: z.array(routeSchema).min(1),
  heatmap: heatmapSchema,
})

export const errorSchema = z.object({
  error: z.object({
    code: z.string(),
    message: z.string(),
    field: z.string().nullable(),
  }),
})

export type Place = z.infer<typeof placeSchema>
export type Level = z.infer<typeof levelSchema>
export type Cause = z.infer<typeof causeSchema>
export type Checkpoint = z.infer<typeof checkpointSchema>
export type Route = z.infer<typeof routeSchema>
export type Heatmap = z.infer<typeof heatmapSchema>
export type Plan = z.infer<typeof planSchema>

export const INTERVALS_MI = [10, 25, 50] as const

export type TripRequest = {
  origin: Place
  destination: Place
  depart_at: string
  load_lb: number
  interval_mi: (typeof INTERVALS_MI)[number]
}
