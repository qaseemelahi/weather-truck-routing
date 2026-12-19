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

/** `code` is the server's error code, or `network` or `server` when no error body arrived. */
export class ApiError extends Error {
  readonly code: string
  readonly field: string | null

  constructor(code: string, message: string, field: string | null = null) {
    super(message)
    this.code = code
    this.field = field
  }
}

async function request<T>(path: string, schema: z.ZodType<T>, init: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(`${API_URL}${path}`, init)
  } catch (cause) {
    if (init.signal?.aborted) throw cause
    throw new ApiError(
      'network',
      navigator.onLine
        ? 'The routing server is not answering. Try again in a minute.'
        : 'You are offline. Reconnect and try again.',
    )
  }
  const body: unknown = await response.json().catch(() => null)
  if (!response.ok) {
    const failure = errorSchema.safeParse(body)
    if (failure.success) {
      const { code, message, field } = failure.data.error
      throw new ApiError(code, message, field)
    }
    throw new ApiError(
      'server',
      `The routing server failed (HTTP ${response.status}). Try again in a minute.`,
    )
  }
  const parsed = schema.safeParse(body)
  if (!parsed.success) {
    throw new ApiError('server', 'The routing server sent a reply this page cannot read.')
  }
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
