import { LngLatBounds, type GeoJSONSource, type Map } from 'maplibre-gl'
import type { Route } from '../../api/types'
import { cutLine } from '../../lib/cutLine'
import { LEVEL_COLOR } from '../../lib/risk'

const ROUTES = 'routes'
const STRETCHES = 'route-stretches'
const STOPS = 'stops'
const TRUCK = 'truck'
const CHECKPOINTS = 'checkpoints'
const OTHER_CHECKPOINTS = 'other-checkpoints'
export const CHECKPOINT_LAYERS = [CHECKPOINTS, OTHER_CHECKPOINTS]
export const ROUTE_LINES = 'route-lines'
const OTHER_STRETCHES = 'other-route-stretches'
const SELECTED_CASING = 'selected-route-casing'
const SELECTED_STRETCHES = 'selected-route-stretches'

const INK = '#16201b'
const EMPTY: Parameters<GeoJSONSource['setData']>[0] = {
  type: 'FeatureCollection',
  features: [],
}
const NO_ROUTE = ''

export function addRouteLayers(map: Map) {
  map.addSource(ROUTES, { type: 'geojson', data: EMPTY })
  map.addSource(STRETCHES, { type: 'geojson', data: EMPTY })
  map.addSource(STOPS, { type: 'geojson', data: EMPTY })
  map.addSource(CHECKPOINTS, { type: 'geojson', data: EMPTY })
  map.addSource(TRUCK, { type: 'geojson', data: EMPTY })

  const round = { 'line-join': 'round', 'line-cap': 'round' } as const
  map.addLayer({
    id: ROUTE_LINES,
    type: 'line',
    source: ROUTES,
    layout: round,
    // A dark edge keeps the yellow of a Moderate stretch readable on the pale map.
    paint: { 'line-color': INK, 'line-width': 5, 'line-opacity': 0.6 },
  })
  map.addLayer({
    id: OTHER_STRETCHES,
    type: 'line',
    source: STRETCHES,
    layout: round,
    paint: { 'line-color': ['get', 'color'], 'line-width': 3 },
  })
  map.addLayer({
    id: OTHER_CHECKPOINTS,
    type: 'circle',
    source: CHECKPOINTS,
    paint: {
      'circle-radius': ['interpolate', ['linear'], ['zoom'], 4, 2, 8, 3.5],
      'circle-color': ['get', 'color'],
      'circle-opacity': 0.8,
      'circle-stroke-color': '#ffffff',
      'circle-stroke-width': 1,
      'circle-stroke-opacity': 0.8,
    },
  })
  map.addLayer({
    id: SELECTED_CASING,
    type: 'line',
    source: ROUTES,
    layout: round,
    paint: { 'line-color': INK, 'line-width': 9 },
  })
  map.addLayer({
    id: SELECTED_STRETCHES,
    type: 'line',
    source: STRETCHES,
    layout: round,
    paint: { 'line-color': ['get', 'color'], 'line-width': 6 },
  })
  map.addLayer({
    id: 'stops',
    type: 'circle',
    source: STOPS,
    paint: {
      'circle-radius': 7,
      'circle-color': '#ffffff',
      'circle-stroke-color': INK,
      'circle-stroke-width': 2.5,
    },
  })
  map.addLayer({
    id: CHECKPOINTS,
    type: 'circle',
    source: CHECKPOINTS,
    paint: {
      'circle-radius': ['interpolate', ['linear'], ['zoom'], 4, 3, 8, 5.5],
      'circle-color': ['get', 'color'],
      'circle-stroke-color': '#ffffff',
      'circle-stroke-width': ['interpolate', ['linear'], ['zoom'], 4, 1, 8, 1.5],
    },
  })
  map.addLayer({
    id: TRUCK,
    type: 'circle',
    source: TRUCK,
    paint: {
      'circle-radius': 6,
      'circle-color': INK,
      'circle-stroke-color': '#ffffff',
      'circle-stroke-width': 3,
    },
  })
  selectRoute(map, NO_ROUTE)
}

export function showTruck(map: Map, position: [number, number] | undefined) {
  source(map, TRUCK).setData(
    position === undefined ? EMPTY : { type: 'Point', coordinates: position },
  )
}

export function showRoutes(map: Map, routes: Route[]) {
  source(map, ROUTES).setData({
    type: 'FeatureCollection',
    features: routes.map((route) => ({
      type: 'Feature',
      properties: { id: route.id },
      geometry: { type: 'LineString', coordinates: route.geometry },
    })),
  })
  source(map, STRETCHES).setData({
    type: 'FeatureCollection',
    features: routes.flatMap((route) =>
      cutLine(route.geometry, route.segments, route.distance_mi).flatMap((coordinates, index) =>
        coordinates.length < 2
          ? []
          : {
              type: 'Feature' as const,
              properties: { id: route.id, color: LEVEL_COLOR[route.segments[index].level] },
              geometry: { type: 'LineString' as const, coordinates },
            },
      ),
    ),
  })

  source(map, CHECKPOINTS).setData({
    type: 'FeatureCollection',
    features: routes.flatMap((route) =>
      route.checkpoints.map((checkpoint) => ({
        type: 'Feature' as const,
        properties: {
          id: route.id,
          index: checkpoint.index,
          color: LEVEL_COLOR[checkpoint.level],
        },
        geometry: { type: 'Point' as const, coordinates: [checkpoint.lon, checkpoint.lat] },
      })),
    ),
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
}

// Room for the credits at the top and the forecast panel that lies over the bottom.
const FIT_PADDING = { top: 56, right: 40, bottom: 160, left: 40 }
// Padding taller than the map would leave no room to fit anything into.
const MOST_PADDED = { top: 0.15, bottom: 0.4 }

export function fitRoutes(map: Map, routes: Route[], animate: boolean) {
  if (routes.length === 0) return
  const bounds = new LngLatBounds()
  for (const route of routes) for (const point of route.geometry) bounds.extend(point)
  const height = map.getContainer().clientHeight
  const padding = {
    ...FIT_PADDING,
    top: Math.min(FIT_PADDING.top, height * MOST_PADDED.top),
    bottom: Math.min(FIT_PADDING.bottom, height * MOST_PADDED.bottom),
  }
  map.fitBounds(bounds, { padding, animate })
}

export function selectRoute(map: Map, routeId: string | undefined) {
  const id = routeId ?? NO_ROUTE
  for (const layer of [OTHER_STRETCHES, OTHER_CHECKPOINTS])
    map.setFilter(layer, ['!=', ['get', 'id'], id])
  for (const layer of [SELECTED_CASING, SELECTED_STRETCHES, CHECKPOINTS])
    map.setFilter(layer, ['==', ['get', 'id'], id])
}

function source(map: Map, id: string): GeoJSONSource {
  return map.getSource(id) as GeoJSONSource
}
