import { LngLatBounds, type GeoJSONSource, type Map } from 'maplibre-gl'
import type { Checkpoint, Route } from '../../api/types'
import { LEVEL_COLOR } from '../../lib/risk'

const ROUTES = 'routes'
const STOPS = 'stops'
const CHECKPOINTS = 'checkpoints'
export const ROUTE_LINES = 'route-lines'
const SELECTED_CASING = 'selected-route-casing'
const SELECTED_LINE = 'selected-route-line'
const SELECTED_LAYERS = [SELECTED_CASING, SELECTED_LINE]

const ACCENT = '#0f5132'
const OTHER_ROUTE = '#7b8a83'
const EMPTY: Parameters<GeoJSONSource['setData']>[0] = { type: 'FeatureCollection', features: [] }
const NO_ROUTE = ''

export function addRouteLayers(map: Map) {
  map.addSource(ROUTES, { type: 'geojson', data: EMPTY })
  map.addSource(STOPS, { type: 'geojson', data: EMPTY })
  map.addSource(CHECKPOINTS, { type: 'geojson', data: EMPTY })

  const round = { 'line-join': 'round', 'line-cap': 'round' } as const
  map.addLayer({
    id: ROUTE_LINES,
    type: 'line',
    source: ROUTES,
    layout: round,
    paint: { 'line-color': OTHER_ROUTE, 'line-width': 4, 'line-opacity': 0.7 },
  })
  map.addLayer({
    id: SELECTED_CASING,
    type: 'line',
    source: ROUTES,
    layout: round,
    paint: { 'line-color': '#ffffff', 'line-width': 9 },
  })
  map.addLayer({
    id: SELECTED_LINE,
    type: 'line',
    source: ROUTES,
    layout: round,
    paint: { 'line-color': ACCENT, 'line-width': 5 },
  })
  map.addLayer({
    id: 'stops',
    type: 'circle',
    source: STOPS,
    paint: {
      'circle-radius': 6,
      'circle-color': '#ffffff',
      'circle-stroke-color': ACCENT,
      'circle-stroke-width': 3,
    },
  })
  map.addLayer({
    id: CHECKPOINTS,
    type: 'circle',
    source: CHECKPOINTS,
    paint: {
      'circle-radius': 5,
      'circle-color': ['get', 'color'],
      'circle-stroke-color': '#ffffff',
      'circle-stroke-width': 1.5,
    },
  })
  selectRoute(map, NO_ROUTE)
}

export function showRoutes(map: Map, routes: Route[], animate: boolean) {
  source(map, ROUTES).setData({
    type: 'FeatureCollection',
    features: routes.map((route) => ({
      type: 'Feature',
      properties: { id: route.id },
      geometry: { type: 'LineString', coordinates: route.geometry },
    })),
  })

  const first = routes.at(0)
  if (first === undefined) {
    source(map, STOPS).setData(EMPTY)
    return
  }
  const ends = [first.geometry[0], first.geometry[first.geometry.length - 1]]
  source(map, STOPS).setData({
    type: 'FeatureCollection',
    features: ends.map((coordinates) => ({
      type: 'Feature',
      properties: {},
      geometry: { type: 'Point', coordinates },
    })),
  })

  const bounds = new LngLatBounds()
  for (const route of routes) for (const point of route.geometry) bounds.extend(point)
  map.fitBounds(bounds, { padding: 56, animate })
}

export function showCheckpoints(map: Map, checkpoints: Checkpoint[]) {
  source(map, CHECKPOINTS).setData({
    type: 'FeatureCollection',
    features: checkpoints.map((checkpoint) => ({
      type: 'Feature',
      properties: { color: LEVEL_COLOR[checkpoint.level] },
      geometry: { type: 'Point', coordinates: [checkpoint.lon, checkpoint.lat] },
    })),
  })
}

export function selectRoute(map: Map, routeId: string | undefined) {
  for (const layer of SELECTED_LAYERS) {
    map.setFilter(layer, ['==', ['get', 'id'], routeId ?? NO_ROUTE])
  }
}

function source(map: Map, id: string): GeoJSONSource {
  return map.getSource(id) as GeoJSONSource
}
