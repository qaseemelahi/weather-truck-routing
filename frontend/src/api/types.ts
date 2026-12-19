import { z } from 'zod'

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
  rain_in_hr: z.number().nullable(),
  snow_in_hr: z.number().nullable(),
  level: levelSchema,
  cause: causeSchema,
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
  checkpoints: z.array(checkpointSchema),
})

export const planSchema = z.object({
  recommended_route_id: z.string().nullable(),
  recommendation_reason: z.string().nullable(),
  warnings: z.array(z.string()),
  routes: z.array(routeSchema).min(1),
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
export type Plan = z.infer<typeof planSchema>

export const INTERVALS_MI = [10, 25, 50] as const

export type TripRequest = {
  origin: Place
  destination: Place
  depart_at: string
  load_lb: number
  interval_mi: (typeof INTERVALS_MI)[number]
}
