import { Map, setWorkerUrl, type MapLayerMouseEvent } from 'maplibre-gl'
import 'maplibre-gl/dist/maplibre-gl.css'
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url'
import { useEffect, useRef, useState } from 'react'
import type { Checkpoint, Route } from '../../api/types'
import {
  addRouteLayers,
  ROUTE_LINES,
  selectRoute,
  showCheckpoints,
  showRoutes,
} from './routeLayers'

// MapLibre 6 cannot locate its own worker file inside a bundle.
setWorkerUrl(workerUrl)

const STYLE_URL = 'https://tiles.openfreemap.org/styles/positron'
const CONTIGUOUS_US: [number, number, number, number] = [-125, 24, -66, 50]
const NO_CHECKPOINTS: Checkpoint[] = []

type Props = {
  routes: Route[]
  selectedId: string | undefined
  onSelect: (routeId: string) => void
  busy: boolean
}

export function MapView({ routes, selectedId, onSelect, busy }: Props) {
  const container = useRef<HTMLDivElement>(null)
  const [map, setMap] = useState<Map | null>(null)

  useEffect(() => {
    const created = new Map({
      container: container.current!,
      style: STYLE_URL,
      bounds: CONTIGUOUS_US,
      dragRotate: false,
      pitchWithRotate: false,
    })
    created.once('load', () => {
      addRouteLayers(created)
      setMap(created)
    })
    return () => {
      setMap(null)
      created.remove()
    }
  }, [])

  useEffect(() => {
    if (map === null) return
    const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    showRoutes(map, routes, !reduceMotion)
  }, [map, routes])

  const checkpoints = routes.find((route) => route.id === selectedId)?.checkpoints ?? NO_CHECKPOINTS
  useEffect(() => {
    if (map === null) return
    selectRoute(map, selectedId)
    showCheckpoints(map, checkpoints)
  }, [map, selectedId, checkpoints])

  useEffect(() => {
    if (map === null) return
    const pick = (event: MapLayerMouseEvent) => {
      const routeId: unknown = event.features?.[0]?.properties.id
      if (typeof routeId === 'string') onSelect(routeId)
    }
    const point = () => (map.getCanvas().style.cursor = 'pointer')
    const unpoint = () => (map.getCanvas().style.cursor = '')
    map.on('click', ROUTE_LINES, pick)
    map.on('mouseenter', ROUTE_LINES, point)
    map.on('mouseleave', ROUTE_LINES, unpoint)
    return () => {
      map.off('click', ROUTE_LINES, pick)
      map.off('mouseenter', ROUTE_LINES, point)
      map.off('mouseleave', ROUTE_LINES, unpoint)
    }
  }, [map, onSelect])

  return (
    <section aria-label="Map of the routes" className="relative h-full w-full">
      <div ref={container} className="h-full w-full" />
      {busy ? (
        <div className="absolute inset-0 grid place-items-center bg-white/60" role="status">
          <p className="rounded-ui bg-surface px-4 py-2 text-sm font-medium shadow">
            Finding truck routes…
          </p>
        </div>
      ) : null}
    </section>
  )
}
