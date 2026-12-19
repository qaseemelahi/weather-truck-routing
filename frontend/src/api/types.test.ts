import { expect, test } from 'vitest'
import realPlan from './plan.fixture.json'
import { planSchema } from './types'

test('a plan from the server is read, with one risk byte per cell and hour', () => {
  const plan = planSchema.parse(realPlan)

  expect(plan.routes.map((route) => route.id)).toEqual(['r1', 'r2'])
  expect(plan.heatmap.risk).toBeInstanceOf(Uint8Array)
  expect(plan.heatmap.risk).toHaveLength(plan.heatmap.cells.length * 49)
})

test.each([
  ['is not base64', 'not base64!'],
  ['has too few bytes', 'AAAA'],
])('a heatmap whose risk %s is refused, not thrown', (_, risk) => {
  const broken = { ...realPlan, heatmap: { ...realPlan.heatmap, risk } }

  expect(planSchema.safeParse(broken).success).toBe(false)
})
