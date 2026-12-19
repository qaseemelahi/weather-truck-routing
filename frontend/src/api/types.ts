import { z } from 'zod'

export const placeSchema = z.object({
  label: z.string(),
  lat: z.number(),
  lon: z.number(),
})

const routeSchema = z.object({
  id: z.string(),
  label: z.string(),
  distance_mi: z.number(),
  duration_s: z.number(),
  arrive_at: z.iso.datetime(),
  geometry: z.array(z.tuple([z.number(), z.number()])),
})

export const planSchema = z.object({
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
