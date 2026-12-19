import { z } from 'zod'
import {
  errorSchema,
  placeSchema,
  planSchema,
  type Place,
  type Plan,
  type TripRequest,
} from './types'

const API_URL = import.meta.env.VITE_API_URL

export class ApiError extends Error {
  readonly field: string | null

  constructor(message: string, field: string | null = null) {
    super(message)
    this.field = field
  }
}

async function request<T>(path: string, schema: z.ZodType<T>, init: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(`${API_URL}${path}`, init)
  } catch (cause) {
    if (init.signal?.aborted) throw cause
    throw new ApiError('Could not reach the routing server. Check your connection and try again.')
  }
  const body: unknown = await response.json().catch(() => null)
  if (!response.ok) {
    const failure = errorSchema.safeParse(body)
    if (failure.success) throw new ApiError(failure.data.error.message, failure.data.error.field)
    throw new ApiError(`The routing server failed (HTTP ${response.status}).`)
  }
  const parsed = schema.safeParse(body)
  if (!parsed.success) throw new ApiError('The routing server sent a reply this page cannot read.')
  return parsed.data
}

export function searchPlaces(query: string, signal: AbortSignal): Promise<Place[]> {
  return request(`/api/places?q=${encodeURIComponent(query)}`, z.array(placeSchema), { signal })
}

export function fetchPlan(trip: TripRequest): Promise<Plan> {
  return request('/api/plan', planSchema, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(trip),
  })
}
