import { expect, test } from 'vitest'
import { cutLine } from './cutLine'

const EQUATOR: [number, number][] = [
  [0, 0],
  [1, 0],
  [2, 0],
  [4, 0],
]
const MILES = 276.4

test('a single stretch keeps the whole line', () => {
  expect(cutLine(EQUATOR, [{ from_mi: 0, to_mi: MILES }], MILES)).toEqual([EQUATOR])
})

test('neighbouring pieces meet on the cut point', () => {
  const stretches = [
    { from_mi: 0, to_mi: MILES * 0.375 },
    { from_mi: MILES * 0.375, to_mi: MILES },
  ]

  const [first, second] = cutLine(EQUATOR, stretches, MILES)

  expect(first.at(-1)).toEqual(second[0])
  expect(first.map(([lon]) => lon)).toEqual([0, 1, expect.closeTo(1.5, 3)])
  expect(second.map(([lon]) => lon)).toEqual([expect.closeTo(1.5, 3), 2, 4])
})

test('a cut on a point of the line does not repeat that point', () => {
  const line: [number, number][] = [
    [0, 0],
    [1, 0],
    [2, 0],
  ]
  const stretches = [
    { from_mi: 0, to_mi: 1 },
    { from_mi: 1, to_mi: 2 },
  ]

  expect(cutLine(line, stretches, 2)).toEqual([
    [
      [0, 0],
      [1, 0],
    ],
    [
      [1, 0],
      [2, 0],
    ],
  ])
})

test('miles are scaled to the length of the drawn line', () => {
  const routeMiles = MILES * 2
  const stretches = [
    { from_mi: 0, to_mi: routeMiles / 4 },
    { from_mi: routeMiles / 4, to_mi: routeMiles },
  ]

  const [first] = cutLine(EQUATOR, stretches, routeMiles)

  expect(first.at(-1)?.[0]).toBeCloseTo(1, 3)
})

test('the last piece always reaches the end of the line', () => {
  const stretches = [
    { from_mi: 0, to_mi: 100 },
    { from_mi: 100, to_mi: 250 },
  ]

  const pieces = cutLine(EQUATOR, stretches, MILES)

  expect(pieces.at(-1)?.at(-1)).toEqual([4, 0])
})

test('several stretches inside one span of the line each get a piece', () => {
  const line: [number, number][] = [
    [0, 0],
    [4, 0],
  ]
  const stretches = [
    { from_mi: 0, to_mi: MILES / 4 },
    { from_mi: MILES / 4, to_mi: MILES / 2 },
    { from_mi: MILES / 2, to_mi: MILES },
  ]

  const pieces = cutLine(line, stretches, MILES)

  expect(pieces.map((piece) => piece.map(([lon]) => Math.round(lon * 100) / 100))).toEqual([
    [0, 1],
    [1, 2],
    [2, 4],
  ])
})
