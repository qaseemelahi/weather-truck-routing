import { AttributionControl, Map, setWorkerUrl } from 'maplibre-gl'
import 'maplibre-gl/dist/maplibre-gl.css'
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url'
import { useEffect, useRef, useState } from 'react'
import type { Heatmap, Route } from '../../api/types'
import { timeAtHour } from '../../lib/time'
import { truckPosition } from '../../lib/truck'
import { useHour } from '../../state/hour'
import { CheckpointPopup } from './CheckpointPopup'
import { showHeatmap } from './heatmapLayer'
import { MapPopup } from './MapPopup'
import { addRouteLayers, selectRoute, showRoutes, showTruck } from './routeLayers'
import { RouteSummary } from './RouteSummary'
import { useMapPointer } from './useMapPointer'

// MapLibre 6 cannot locate its own worker file inside a bundle.
setWorkerUrl(workerUrl)

const STYLE_URL = 'https://tiles.openfreemap.org/styles/positron'
const CONTIGUOUS_US: [number, number, number, number] = [-125, 24, -66, 50]

type Props = {
  routes: Route[]
  heatmap: Heatmap | undefined
  selectedId: string | undefined
  onSelect: (routeId: string) => void
  busy: boolean
}

export function MapView({ routes, heatmap, selectedId, onSelect, busy }: Props) {
  const container = useRef<HTMLDivElement>(null)
  const [map, setMap] = useState<Map | null>(null)

  useEffect(() => {
    const created = new Map({
      container: container.current!,
      style: STYLE_URL,
      bounds: CONTIGUOUS_US,
      dragRotate: false,
      pitchWithRotate: false,
      attributionControl: false,
    })
    // The forecast panel covers the bottom of the map, where the credits normally sit.
    created.addControl(new AttributionControl({ compact: true }), 'top-right')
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

  useEffect(() => {
    if (map === null) return
    selectRoute(map, selectedId)
  }, [map, selectedId])

  useEffect(() => {
    if (map === null) return
    const paint = showHeatmap(map, heatmap)
    let frame = 0
    const paintCurrentHour = () => {
      frame = 0
      paint(useHour.getState().hour)
    }
    paintCurrentHour()
    // However often the slider moves, the heatmap is redrawn once per frame.
    const unsubscribe = useHour.subscribe(() => {
      if (frame === 0) frame = requestAnimationFrame(paintCurrentHour)
    })
    return () => {
      unsubscribe()
      cancelAnimationFrame(frame)
    }
  }, [map, heatmap])

  const selected = routes.find((route) => route.id === selectedId)
  const start = heatmap?.start
  useEffect(() => {
    if (map === null) return
    const placeTruck = () => {
      const at = start && timeAtHour(start, useHour.getState().hour).getTime()
      showTruck(map, selected && at ? truckPosition(selected, at) : undefined)
    }
    placeTruck()
    return useHour.subscribe(placeTruck)
  }, [map, selected, start])

  const { openCheckpoint, hovered, close } = useMapPointer(map, routes, selectedId, onSelect)

  return (
    <section aria-label="Map of the routes" className="relative h-full w-full">
      <div ref={container} className="h-full w-full" />
      {map !== null && openCheckpoint !== null ? (
        <MapPopup map={map} at={[openCheckpoint.lon, openCheckpoint.lat]} onClose={close}>
          <CheckpointPopup checkpoint={openCheckpoint} />
        </MapPopup>
      ) : null}
      {map !== null && hovered !== null ? (
        <MapPopup map={map} at={hovered.at} followsPointer>
          <RouteSummary route={hovered.route} />
        </MapPopup>
      ) : null}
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
