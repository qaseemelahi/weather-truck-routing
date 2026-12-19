import { expect, test } from 'vitest'
import {
  buildSurface,
  decodeBase64,
  LEVEL_ALPHA,
  paintHour,
  risksAtHour,
  UNKNOWN_RISK,
  type Surface,
} from './heatmap'

test('base64 text becomes the bytes it stands for', () => {
  expect([...decodeBase64('AEvI/w==')]).toEqual([0, 75, 200, 255])
})

test('each hour holds one byte per cell, hour after hour', () => {
  const twoCellsThreeHours = Uint8Array.of(1, 2, 3, 4, 5, 6)

  expect([...risksAtHour(twoCellsThreeHours, 2, 0)]).toEqual([1, 2])
  expect([...risksAtHour(twoCellsThreeHours, 2, 2)]).toEqual([5, 6])
})

const GREEN = [0x2f, 0x8f, 0x6b]
const YELLOW = [0xe0, 0xb1, 0x00]
const GREY = [0x8a, 0x93, 0x8e]
const WEST_AND_EAST: [number, number][] = [
  [-88.5, 41.5],
  [-87.5, 41.5],
]
const surface = buildSurface(WEST_AND_EAST, 1)

function painted(risks: number[], onto: Surface = surface) {
  const pixels = new Uint8ClampedArray(onto.width * onto.height * 4)
  paintHour(onto, Uint8Array.from(risks), pixels)
  const middleRow = Math.floor(onto.height / 2)
  return (lon: number) => {
    const x = Math.floor(((lon - onto.west) / (onto.east - onto.west)) * onto.width)
    const at = (middleRow * onto.width + x) * 4
    return { color: [...pixels.subarray(at, at + 3)], alpha: pixels[at + 3] / 255 }
  }
}

test('the picture reaches one cell past the outermost cell centres', () => {
  expect([surface.west, surface.east, surface.south, surface.north]).toEqual([
    -89.5, -86.5, 40.5, 42.5,
  ])
})

test('a pixel is always one of the level colours, never a mix of two', () => {
  const at = painted([0, 99])

  const colors = [-88.5, -88.2, -88.05, -87.95, -87.5].map((lon) => at(lon).color)

  expect(colors).toEqual([GREEN, GREEN, GREEN, YELLOW, YELLOW])
})

test('a level gets more solid towards the next one and calm land stays clear', () => {
  const at = painted([0, 99])

  const alphas = [-88.45, -88.2, -88.0, -87.8, -87.55].map((lon) => at(lon).alpha)

  expect(alphas).toEqual([...alphas].sort((a, b) => a - b))
  expect(alphas[0]).toBeLessThan(0.1)
  expect(alphas[4]).toBeGreaterThan(LEVEL_ALPHA[1])
})

test('a cell without a forecast is grey and does not shift its neighbour', () => {
  const at = painted([40, UNKNOWN_RISK])

  expect(at(-87.55).color).toEqual(GREY)
  expect(at(-88.2).color).toEqual(GREEN)
  expect(at(-88.2).alpha).toBeCloseTo(painted([40, 40])(-88.2).alpha, 2)
})

test('the picture fades to nothing past the last cells', () => {
  const at = painted([150, 150])

  expect(at(-88.5).alpha).toBeGreaterThan(at(-89.0).alpha)
  expect(at(-89.0).alpha).toBeGreaterThan(at(-89.45).alpha)
  expect(at(-89.45).alpha).toBeLessThan(0.05)
})

test('a gap in the grid is left empty', () => {
  const farApart = buildSurface(
    [
      [-90.5, 41.5],
      [-87.5, 41.5],
    ],
    1,
  )

  expect(painted([150, 150], farApart)(-89.0).alpha).toBe(0)
})

const RED = [0xc9, 0x2a, 0x2a]
const PURPLE = [0x6a, 0x1b, 0x9a]
const THREE_BY_THREE: [number, number][] = [-89.5, -88.5, -87.5].flatMap((lon) =>
  [40.5, 41.5, 42.5].map((lat): [number, number] => [lon, lat]),
)
const grid = buildSurface(THREE_BY_THREE, 1)

function paintedNearCentre(centre: number, lonShift: number, latShift: number) {
  const risks = THREE_BY_THREE.map(([lon, lat]) => (lon === -88.5 && lat === 41.5 ? centre : 0))
  const pixels = new Uint8ClampedArray(grid.width * grid.height * 4)
  paintHour(grid, Uint8Array.from(risks), pixels)
  const mercator = (lat: number) => Math.log(Math.tan(Math.PI / 4 + (lat * Math.PI) / 360))
  const x = Math.floor(((-88.5 + lonShift - grid.west) / (grid.east - grid.west)) * grid.width)
  const share =
    (mercator(grid.north) - mercator(41.5 + latShift)) /
    (mercator(grid.north) - mercator(grid.south))
  const at = (Math.floor(share * grid.height) * grid.width + x) * 4
  return { color: [...pixels.subarray(at, at + 3)], alpha: pixels[at + 3] / 255 }
}

const AROUND_THE_CENTRE: [number, number][] = [
  [0, 0],
  [0.15, 0],
  [-0.15, 0],
  [0, 0.15],
  [0, -0.15],
]

test('a lone cell raised by a load rule shows its own level around its centre', () => {
  const severeByLoad = 199

  for (const [lon, lat] of AROUND_THE_CENTRE) {
    expect(paintedNearCentre(severeByLoad, lon, lat).color).toEqual(RED)
  }
})

test('a lone No Travel cell shows its own level around its centre', () => {
  const noTravel = 249

  for (const [lon, lat] of AROUND_THE_CENTRE) {
    expect(paintedNearCentre(noTravel, lon, lat).color).toEqual(PURPLE)
  }
})

test('the top of a level is as solid as that level gets, never more', () => {
  const severe = paintedNearCentre(199, 0, 0).alpha
  const noTravel = paintedNearCentre(249, 0, 0).alpha

  expect(severe).toBeGreaterThan(LEVEL_ALPHA[3])
  expect(severe).toBeLessThanOrEqual(LEVEL_ALPHA[4] + 0.01)
  expect(noTravel).toBeGreaterThanOrEqual(LEVEL_ALPHA[4] - 0.01)
  expect(noTravel).toBeLessThanOrEqual(LEVEL_ALPHA[5] + 0.01)
})
