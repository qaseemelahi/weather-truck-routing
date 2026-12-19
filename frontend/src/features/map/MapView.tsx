import { AttributionControl, Map, setWorkerUrl, type StyleSpecification } from 'maplibre-gl'
import 'maplibre-gl/dist/maplibre-gl.css'
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url'
import { useEffect, useRef, useState } from 'react'
import type { Heatmap, Route } from '../../api/types'
import { prefersReducedMotion } from '../../lib/motion'
import { timeAtHour } from '../../lib/time'
import { truckPosition } from '../../lib/truck'
import { useHour } from '../../state/hour'
import { CheckpointPopup } from './CheckpointPopup'
import { showHeatmap } from './heatmapLayer'
import { MapPopup } from './MapPopup'
import { useElapsedSeconds } from '../../lib/useElapsedSeconds'
import { addRouteLayers, fitRoutes, selectRoute, showRoutes, showTruck } from './routeLayers'
import { RouteSummary } from './RouteSummary'
import { useMapPointer } from './useMapPointer'

// MapLibre 6 cannot locate its own worker file inside a bundle.
setWorkerUrl(workerUrl)

const STYLE_URL = 'https://tiles.openfreemap.org/styles/positron'
const CONTIGUOUS_US: [number, number, number, number] = [-125, 24, -66, 50]
// Routes and weather are drawn on this when the background map cannot be fetched.
const PLAIN_STYLE: StyleSpecification = {
  version: 8,
  sources: {},
  layers: [{ id: 'background', type: 'background', paint: { 'background-color': '#e9ecea' } }],
}
const REFIT_CHANGE = 0.2
const REFIT_DELAY_MS = 150

type Props = {
  routes: Route[]
  heatmap: Heatmap | undefined
  selectedId: string | undefined
  onSelect: (routeId: string) => void
  busy: boolean
  /** Nothing has been planned yet. */
  empty: boolean
}

type Size = { width: number; height: number }

function sizeOf(map: Map): Size {
  const { clientWidth, clientHeight } = map.getContainer()
  return { width: clientWidth, height: clientHeight }
}

function changedALot(from: Size, to: Size): boolean {
  return (
    Math.abs(to.width - from.width) > from.width * REFIT_CHANGE ||
    Math.abs(to.height - from.height) > from.height * REFIT_CHANGE
  )
}

export default function MapView({ routes, heatmap, selectedId, onSelect, busy, empty }: Props) {
  const container = useRef<HTMLDivElement>(null)
  const [map, setMap] = useState<Map | null>(null)
  const [basemap, setBasemap] = useState<'ok' | 'missing' | 'patchy'>('ok')
  const waitedSeconds = useElapsedSeconds(busy)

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
    let styleArrived = false
    created.once('style.load', () => {
      styleArrived = true
    })
    let tileFailed = false
    created.on('error', (event) => {
      if ('tile' in event) {
        tileFailed = true
        setBasemap((current) => (current === 'missing' ? current : 'patchy'))
      } else if (!styleArrived) {
        setBasemap('missing')
        created.setStyle(PLAIN_STYLE)
      }
    })
    // The note goes once the tiles in view have all arrived again.
    created.on('idle', () => {
      if (!tileFailed) setBasemap((current) => (current === 'patchy' ? 'ok' : current))
      tileFailed = false
    })
    return () => {
      setMap(null)
      created.remove()
    }
  }, [])

  useEffect(() => {
    if (map === null) return
    showRoutes(map, routes)
    fitRoutes(map, routes, !prefersReducedMotion())
    // A window turned or resized a lot would leave the routes off-centre or cut off.
    let fitted = sizeOf(map)
    let timer = 0
    const refit = () => {
      clearTimeout(timer)
      timer = window.setTimeout(() => {
        const size = sizeOf(map)
        if (!changedALot(fitted, size)) return
        fitted = size
        fitRoutes(map, routes, false)
      }, REFIT_DELAY_MS)
    }
    map.on('resize', refit)
    return () => {
      map.off('resize', refit)
      clearTimeout(timer)
    }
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
        <MapPopup map={map} at={hovered.at} followsPointer={hovered.follows}>
          <RouteSummary route={hovered.route} />
        </MapPopup>
      ) : null}
      {basemap === 'ok' ? null : (
        <p
          role="status"
          className="absolute top-10 left-2 max-w-[80%] rounded-ui border border-line bg-surface px-3 py-1.5 text-xs text-warn shadow-sm"
        >
          {basemap === 'missing'
            ? 'The background map did not load. Routes and weather are still drawn.'
            : 'Parts of the background map did not load.'}
        </p>
      )}
      {empty && !busy ? (
        <div className="pointer-events-none absolute inset-0 grid place-items-center p-4">
          <p className="max-w-xs rounded-ui border border-line bg-surface/95 px-4 py-3 text-sm shadow-sm">
            Enter an origin and a destination, then press <strong>Find routes</strong>. Up to three
            truck routes are drawn here, coloured by the weather risk along them.
          </p>
        </div>
      ) : null}
      {busy ? (
        <div className="absolute inset-0 grid place-items-center bg-white/60">
          <p className="rounded-ui bg-surface px-4 py-2 text-center text-sm font-medium shadow">
            Finding truck routes and their weather…
            <span aria-hidden="true" className="block font-normal text-muted tabular-nums">
              {waitedSeconds} s so far. A long trip can take 26 s.
            </span>
          </p>
        </div>
      ) : null}
    </section>
  )
}
