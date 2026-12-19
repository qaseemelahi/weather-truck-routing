import { expect, test } from 'vitest'
import { formatDuration, hoursLater, timeAtHour, toInputValue } from './time'

test.each([
  [59 * 60, '59 min'],
  [60 * 60, '1 h 0 min'],
  [56_880, '15 h 48 min'],
  [29, '0 min'],
  [3_599, '1 h 0 min'],
])('%i seconds of driving reads %s', (seconds, text) => {
  expect(formatDuration(seconds)).toBe(text)
})

test('slider hour 0 is the departure hour', () => {
  expect(timeAtHour('2026-12-21T13:00:00Z', 0).toISOString()).toBe('2026-12-21T13:00:00.000Z')
})

test('slider hours count on from the departure hour, across days', () => {
  expect(timeAtHour('2026-12-21T13:00:00Z', 48).toISOString()).toBe('2026-12-23T13:00:00.000Z')
  expect(timeAtHour('2026-12-31T20:00:00Z', 5).toISOString()).toBe('2027-01-01T01:00:00.000Z')
})

test('a date fills a datetime-local input in local time', () => {
  const local = new Date(2026, 11, 21, 9, 5)

  expect(toInputValue(local)).toBe('2026-12-21T09:05')
})

test.each([
  [0, 'departure hour'],
  [1, '1 hour later'],
  [48, '48 hours later'],
])('slider hour %i is read out as "%s"', (hour, text) => {
  expect(hoursLater(hour)).toBe(text)
})
