import { expect, test } from 'vitest'
import { gustAbove } from './risk'

test('a gust stronger than the wind is shown', () => {
  expect(gustAbove(18.2, 27)).toBe(27)
})

test.each([
  [20, 14.5],
  [20, 20],
  [null, 30],
  [20, null],
])('wind %s with gust %s shows no gust', (wind, gust) => {
  expect(gustAbove(wind, gust)).toBeNull()
})
