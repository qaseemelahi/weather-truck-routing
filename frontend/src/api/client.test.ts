import { afterEach, expect, test, vi } from 'vitest'
import { ApiError, fetchPlan } from './client'
import type { TripRequest } from './types'

const TRIP: TripRequest = {
  origin: { label: 'Chicago, Illinois', lat: 41.88, lon: -87.62 },
  destination: { label: 'Denver, Colorado', lat: 39.74, lon: -104.98 },
  depart_at: '2027-01-10T13:00:00Z',
  load_lb: 40_000,
  interval_mi: 25,
}

async function failure(reply: () => Promise<Response>, online = true): Promise<ApiError> {
  vi.stubGlobal('fetch', reply)
  vi.stubGlobal('navigator', { onLine: online })
  return fetchPlan(TRIP).then(
    () => Promise.reject(new Error('the plan did not fail')),
    (error: ApiError) => error,
  )
}

afterEach(() => vi.unstubAllGlobals())

test("the server's error code, sentence and field are kept", async () => {
  const body = { error: { code: 'no_route', message: 'No truck route.', field: null } }

  const error = await failure(async () => Response.json(body, { status: 422 }))

  expect(error).toMatchObject({ code: 'no_route', message: 'No truck route.', field: null })
})

test('a failure without an error body names the HTTP status', async () => {
  const error = await failure(async () => new Response('<html>Bad gateway</html>', { status: 502 }))

  expect(error.code).toBe('server')
  expect(error.message).toContain('HTTP 502')
})

test('a server that cannot be reached is told apart from being offline', async () => {
  const unreachable = () => Promise.reject(new TypeError('Failed to fetch'))

  const down = await failure(unreachable)
  const offline = await failure(unreachable, false)

  expect(down).toMatchObject({ code: 'network', message: expect.stringContaining('not answering') })
  expect(offline).toMatchObject({ code: 'network', message: expect.stringContaining('offline') })
})

test('a reply that is not a plan is refused', async () => {
  const error = await failure(async () => Response.json({ routes: [] }))

  expect(error.message).toContain('cannot read')
})
