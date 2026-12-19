import { expect, test } from 'vitest'
import realPlan from '../api/plan.fixture.json'
import { planSchema } from '../api/types'
import { truckPosition } from './truck'

const route = planSchema.parse(realPlan).routes[0]
const [first, second] = route.checkpoints
const leaves = Date.parse(first.eta)
const start = route.geometry[0]
const end = route.geometry[route.geometry.length - 1]

test('the truck waits at the start until it leaves', () => {
  expect(truckPosition(route, leaves - 3_600_000)).toEqual(start)
  expect(truckPosition(route, leaves)).toEqual(start)
})

test('the truck stays at the end once it has arrived', () => {
  expect(truckPosition(route, Date.parse(route.arrive_at) + 3_600_000)).toEqual(end)
})

test('between two checkpoints the truck is part of the way along the line', () => {
  const halfway = (leaves + Date.parse(second.eta)) / 2

  const [lon, lat] = truckPosition(route, halfway)

  expect(lat).toBeGreaterThan(Math.min(start[1], end[1]))
  expect(lat).toBeLessThan(Math.max(start[1], end[1]))
  expect(lon).toBeLessThan(Math.max(start[0], end[0]))
})
