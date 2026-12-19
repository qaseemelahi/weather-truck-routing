import { LEVEL_COLOR, RISK_ORDER } from './risk'

const STEPS_PER_LEVEL = 50
export const UNKNOWN_RISK = 255
// Enough pixels for a smooth edge between levels, few enough to redraw within a frame.
const MAX_PIXELS_PER_CELL = 32
const MAX_PIXELS = 160_000
const NEIGHBOURS = 4
const NO_CELL = -1

/** Opacity at the bottom of each level and at the top of the last: calm land stays clear. */
export const LEVEL_ALPHA = [0.08, 0.3, 0.44, 0.56, 0.66, 0.66]
const UNKNOWN_ALPHA = 0.4

export function decodeBase64(text: string): Uint8Array {
  return Uint8Array.from(atob(text), (character) => character.charCodeAt(0))
}

export function risksAtHour(risk: Uint8Array, cellCount: number, hour: number): Uint8Array {
  return risk.subarray(hour * cellCount, (hour + 1) * cellCount)
}

/** A picture one cell wider than the cells on every side, with pixel rows evenly spaced on a
 *  Web Mercator map. Each pixel knows the four cell centres around it and their weights. */
export type Surface = {
  width: number
  height: number
  west: number
  east: number
  south: number
  north: number
  cells: Int32Array
  weights: Float32Array
}

export function buildSurface(centres: [number, number][], cellDeg: number): Surface {
  const firstLon = Math.min(...centres.map(([lon]) => lon))
  const firstLat = Math.min(...centres.map(([, lat]) => lat))
  const columnOf = (lon: number) => Math.round((lon - firstLon) / cellDeg)
  const rowOf = (lat: number) => Math.round((lat - firstLat) / cellDeg)
  const columns = Math.max(...centres.map(([lon]) => columnOf(lon))) + 1
  const rows = Math.max(...centres.map(([, lat]) => rowOf(lat))) + 1
  const cellAt = new Int32Array(columns * rows).fill(NO_CELL)
  centres.forEach(([lon, lat], cell) => (cellAt[rowOf(lat) * columns + columnOf(lon)] = cell))

  const perCell = Math.min(
    MAX_PIXELS_PER_CELL,
    Math.floor(Math.sqrt(MAX_PIXELS / ((columns + 1) * (rows + 1)))),
  )
  const width = (columns + 1) * perCell
  const height = (rows + 1) * perCell
  const west = firstLon - cellDeg
  const south = firstLat - cellDeg
  const north = firstLat + rows * cellDeg
  const top = mercatorY(north)
  const bottom = mercatorY(south)
  const cells = new Int32Array(width * height * NEIGHBOURS).fill(NO_CELL)
  const weights = new Float32Array(width * height * NEIGHBOURS)

  for (let y = 0; y < height; y++) {
    const lat = latitudeAt(top + ((y + 0.5) / height) * (bottom - top))
    const v = (lat - firstLat) / cellDeg
    const row = Math.floor(v)
    for (let x = 0; x < width; x++) {
      const u = (x + 0.5) / perCell - 1
      const column = Math.floor(u)
      const at = (y * width + x) * NEIGHBOURS
      for (let corner = 0; corner < NEIGHBOURS; corner++) {
        const right = corner % 2
        const up = corner >> 1
        const c = column + right
        const r = row + up
        if (c < 0 || c >= columns || r < 0 || r >= rows) continue
        cells[at + corner] = cellAt[r * columns + c]
        weights[at + corner] =
          (right ? u - column : 1 - (u - column)) * (up ? v - row : 1 - (v - row))
      }
    }
  }
  return { width, height, west, east: west + (columns + 1) * cellDeg, south, north, cells, weights }
}

const LEVEL_RGB = RISK_ORDER.map((level) => rgb(LEVEL_COLOR[level]))
const UNKNOWN_RGB = rgb(LEVEL_COLOR.unknown)
const TOP_LEVEL = RISK_ORDER.length - 1

/** Fills RGBA `pixels` for one hour: the blended heat picks one level colour and its
 *  opacity. Cells without a forecast are never blended as a number; they turn the pixel grey. */
export function paintHour(surface: Surface, risks: Uint8Array, pixels: Uint8ClampedArray) {
  const { cells, weights } = surface
  for (let pixel = 0; pixel < surface.width * surface.height; pixel++) {
    let known = 0
    let unknown = 0
    let heat = 0
    for (let at = pixel * NEIGHBOURS; at < (pixel + 1) * NEIGHBOURS; at++) {
      const cell = cells[at]
      if (cell === NO_CELL) continue
      const risk = risks[cell]
      if (risk === UNKNOWN_RISK) unknown += weights[at]
      else {
        known += weights[at]
        heat += weights[at] * risk
      }
    }
    let color = UNKNOWN_RGB
    let alpha = UNKNOWN_ALPHA
    if (known >= unknown && known > 0) {
      const levels = heat / known / STEPS_PER_LEVEL
      const level = Math.min(TOP_LEVEL, Math.floor(levels))
      color = LEVEL_RGB[level]
      alpha = LEVEL_ALPHA[level] + (levels - level) * (LEVEL_ALPHA[level + 1] - LEVEL_ALPHA[level])
    }
    pixels[pixel * 4] = color[0]
    pixels[pixel * 4 + 1] = color[1]
    pixels[pixel * 4 + 2] = color[2]
    pixels[pixel * 4 + 3] = (known + unknown) * alpha * 255
  }
}

function rgb(hex: string): [number, number, number] {
  const value = parseInt(hex.slice(1), 16)
  return [value >> 16, (value >> 8) & 255, value & 255]
}

function mercatorY(lat: number): number {
  return Math.log(Math.tan(Math.PI / 4 + (lat * Math.PI) / 360))
}

function latitudeAt(y: number): number {
  return (Math.atan(Math.exp(y)) * 360) / Math.PI - 90
}
