import { expect, test } from 'vitest'
import { alongTrack, hoursFrom, tripInWords } from './ticks'

const START = '2027-01-05T10:00:00Z'

test('hours are counted from the first forecast hour, with the minutes as a fraction', () => {
  expect(hoursFrom(START, '2027-01-05T10:30:00Z')).toBe(0.5)
  expect(hoursFrom(START, '2027-01-06T01:15:00Z')).toBe(15.25)
})

test('first and last hour sit half a thumb inside the ends of the track', () => {
  expect(alongTrack(0, 48)).toBe('calc(10px + (100% - 20px) * 0)')
  expect(alongTrack(48, 48)).toBe('calc(10px + (100% - 20px) * 1)')
  expect(alongTrack(12, 48)).toBe('calc(10px + (100% - 20px) * 0.25)')
})

test('ticks are put in words with the whole hour the slider shows', () => {
  expect(tripInWords(0.5, 15.25, 48)).toBe('Departure is at +0 h. Arrival is at +15 h.')
  expect(tripInWords(0.5, 60, 48)).toBe(
    'Departure is at +0 h. Arrival is after the last hour shown.',
  )
})
