import type { Map, MapMouseEvent } from 'maplibre-gl'
import { useCallback, useEffect, useState } from 'react'
import type { Checkpoint, Route } from '../../api/types'
import { CHECKPOINT_LAYERS, ROUTE_LINES } from './routeLayers'

const REACH_PX = 6

type Stop = { route: Route; checkpoint: Checkpoint }
type Hover = { route: Route; at: [number, number]; follows: boolean }

/** What the pointer has opened on the map: a clicked checkpoint, or the route under it or tapped. */
export function useMapPointer(
  map: Map | null,
  routes: Route[],
  selectedId: string | undefined,
  onSelect: (routeId: string) => void,
) {
  const [opened, setOpened] = useState<Stop | null>(null)
  const [hovered, setHovered] = useState<Hover | null>(null)

  const [seenSelectedId, setSeenSelectedId] = useState(selectedId)
  if (seenSelectedId !== selectedId) {
    setSeenSelectedId(selectedId)
    if (hovered?.route.id !== selectedId) setHovered(null)
    if (opened?.route.id !== selectedId) setOpened(null)
  }

  useEffect(() => {
    if (map === null) return
    const idsUnder = (event: MapMouseEvent, layers: string[]) => {
      const { x, y } = event.point
      const reach: [[number, number], [number, number]] = [
        [x - REACH_PX, y - REACH_PX],
        [x + REACH_PX, y + REACH_PX],
      ]
      return map.queryRenderedFeatures(reach, { layers }).map((hit) => hit.properties)
    }
    // Where routes share a road, the selected one answers.
    const selectedFirst = [...routes].sort(
      (a, b) => Number(b.id === selectedId) - Number(a.id === selectedId),
    )
    const stopUnder = (event: MapMouseEvent): Stop | null => {
      const hits = idsUnder(event, CHECKPOINT_LAYERS)
      for (const route of selectedFirst) {
        const hit = hits.find((properties) => properties.id === route.id)
        if (hit !== undefined) return { route, checkpoint: route.checkpoints[hit.index] }
      }
      return null
    }
    const routeUnder = (event: MapMouseEvent): Route | null => {
      const ids = idsUnder(event, [ROUTE_LINES]).map((properties): unknown => properties.id)
      return selectedFirst.find((route) => ids.includes(route.id)) ?? null
    }

    const click = (event: MapMouseEvent) => {
      const stop = stopUnder(event)
      const route = stop === null ? routeUnder(event) : null
      setOpened(stop)
      // A tap has no hover, so the summary opens where the route was tapped and stays there.
      setHovered(route === null ? null : { route, at: event.lngLat.toArray(), follows: false })
      const routeId = stop?.route.id ?? route?.id
      if (routeId !== undefined) onSelect(routeId)
    }
    const move = (event: MapMouseEvent) => {
      const overStop = stopUnder(event) !== null
      const route = overStop ? null : routeUnder(event)
      map.getCanvas().style.cursor = overStop || route !== null ? 'pointer' : ''
      setHovered((current) => {
        if (route === null) return null
        return current?.route === route
          ? current
          : { route, at: event.lngLat.toArray(), follows: true }
      })
    }
    const leave = () => setHovered(null)
    const key = (event: KeyboardEvent) => {
      if (event.key !== 'Escape') return
      setOpened(null)
      setHovered(null)
      // Focus that sat in the popup would be lost with it.
      if (document.activeElement?.closest('.maplibregl-popup')) map.getCanvas().focus()
    }
    const container = map.getContainer()
    map.on('click', click)
    map.on('mousemove', move)
    map.on('mouseout', leave)
    container.addEventListener('keydown', key)
    return () => {
      map.off('click', click)
      map.off('mousemove', move)
      map.off('mouseout', leave)
      container.removeEventListener('keydown', key)
    }
  }, [map, routes, selectedId, onSelect])

  const close = useCallback(() => {
    setOpened(null)
    map?.getCanvas().focus()
  }, [map])

  const stop = opened !== null && routes.includes(opened.route) ? opened.checkpoint : null
  return {
    openCheckpoint: stop,
    hovered: stop === null && hovered !== null && routes.includes(hovered.route) ? hovered : null,
    close,
  }
}
