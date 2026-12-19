import type { CanvasSource, Map } from 'maplibre-gl'
import type { Heatmap } from '../../api/types'
import { buildSurface, paintHour, risksAtHour } from '../../lib/heatmap'
import { ROUTE_LINES } from './routeLayers'

const HEATMAP = 'heatmap'

/** Puts the plan's heatmap on the map and returns a function that draws one hour of it. */
export function showHeatmap(map: Map, heatmap: Heatmap | undefined): (hour: number) => void {
  if (map.getLayer(HEATMAP) !== undefined) map.removeLayer(HEATMAP)
  if (map.getSource(HEATMAP) !== undefined) map.removeSource(HEATMAP)
  const canvas = document.createElement('canvas')
  const context = canvas.getContext('2d')
  if (heatmap === undefined || heatmap.cells.length === 0 || context === null) return () => {}

  const surface = buildSurface(heatmap.cells, heatmap.cell_deg)
  canvas.width = surface.width
  canvas.height = surface.height
  const image = context.createImageData(surface.width, surface.height)
  const { west, east, south, north } = surface
  map.addSource(HEATMAP, {
    type: 'canvas',
    canvas,
    animate: false,
    coordinates: [
      [west, north],
      [east, north],
      [east, south],
      [west, south],
    ],
  })
  // Below the place names, so the map can still be read through the colours, and below the
  // routes on the plain map that has no names.
  const firstLabels = map.getStyle().layers.find((layer) => layer.type === 'symbol')
  map.addLayer(
    {
      id: HEATMAP,
      type: 'raster',
      source: HEATMAP,
      paint: { 'raster-resampling': 'linear', 'raster-fade-duration': 0 },
    },
    firstLabels?.id ?? ROUTE_LINES,
  )

  return (hour) => {
    paintHour(surface, risksAtHour(heatmap.risk, heatmap.cells.length, hour), image.data)
    context.putImageData(image, 0, 0)
    // A canvas that is not animated is copied to the map only while it plays.
    const source = map.getSource<CanvasSource>(HEATMAP)
    source?.play()
    source?.pause()
  }
}
