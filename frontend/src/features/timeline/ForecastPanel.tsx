import { useEffect, useState } from 'react'
import type { Heatmap } from '../../api/types'
import { LEVEL_ALPHA, UNKNOWN_RISK } from '../../lib/heatmap'
import { LEVEL_COLOR, LEVEL_LABEL, RISK_ORDER } from '../../lib/risk'
import { formatForecastHour, hoursLater } from '../../lib/time'
import { useHour } from '../../state/hour'

const PLAY_STEP_MS = 500

function percent(alpha: number): string {
  return `${Math.round(alpha * 100)}%`
}

/** The map's own colouring of one level: its colour, more solid towards the next level. */
function levelRamp(index: number): string {
  const color = LEVEL_COLOR[RISK_ORDER[index]]
  const from = `color-mix(in srgb, ${color} ${percent(LEVEL_ALPHA[index])}, transparent)`
  const to = `color-mix(in srgb, ${color} ${percent(LEVEL_ALPHA[index + 1])}, transparent)`
  return `linear-gradient(to right, ${from}, ${to})`
}

export function ForecastPanel({ heatmap }: { heatmap: Heatmap }) {
  const hour = useHour((state) => state.hour)
  const setHour = useHour((state) => state.setHour)
  const time = formatForecastHour(heatmap.start, hour)
  const lastHour = heatmap.hours - 1
  const [playing, setPlaying] = useState(false)

  useEffect(() => {
    if (!playing) return
    const timer = setInterval(() => {
      const next = useHour.getState().hour + 1
      setHour(next)
      if (next >= lastHour) setPlaying(false)
    }, PLAY_STEP_MS)
    return () => clearInterval(timer)
  }, [playing, lastHour, setHour])

  function togglePlaying() {
    if (!playing && hour >= lastHour) setHour(0)
    setPlaying(!playing)
  }

  return (
    <section
      aria-label="Weather forecast on the map"
      className="absolute inset-x-2 bottom-2 rounded-ui border border-line bg-surface/95 px-3 py-2.5 shadow-sm md:right-auto md:w-[380px] md:max-w-[calc(100%-1rem)]"
    >
      <div className="flex items-baseline justify-between gap-2 text-sm">
        <label htmlFor="forecast-hour" className="font-medium">
          Weather at
        </label>
        <output htmlFor="forecast-hour" aria-live="off" className="whitespace-nowrap tabular-nums">
          {time} <span className="text-muted">· +{hour} h</span>
        </output>
      </div>
      <div className="mt-1 flex items-center gap-2">
        <button
          type="button"
          onClick={togglePlaying}
          aria-label={playing ? 'Pause the forecast' : 'Play the forecast hour by hour'}
          className="press grid size-7 shrink-0 place-items-center rounded-full border border-line text-xs"
        >
          <span aria-hidden="true">{playing ? '❚❚' : '▶'}</span>
        </button>
        <input
          id="forecast-hour"
          type="range"
          min={0}
          max={lastHour}
          step={1}
          value={hour}
          onChange={(event) => setHour(event.target.valueAsNumber)}
          aria-valuetext={`${time}, ${hoursLater(hour)}`}
          className="block h-6 min-w-0 flex-1 accent-accent"
        />
      </div>
      <ul aria-label="Risk colours on the map" className="mt-1 grid grid-cols-5 gap-px">
        {RISK_ORDER.map((level, index) => (
          <li key={level} className="text-center text-[11px] whitespace-nowrap text-muted">
            <span
              aria-hidden="true"
              className="mb-0.5 block h-2 border border-line"
              style={{ background: levelRamp(index) }}
            />
            {LEVEL_LABEL[level]}
          </li>
        ))}
      </ul>
      {heatmap.risk.includes(UNKNOWN_RISK) ? (
        <p className="mt-1 flex items-center gap-1.5 text-[11px] text-muted">
          <span
            aria-hidden="true"
            className="size-2.5 rounded-sm"
            style={{ backgroundColor: LEVEL_COLOR.unknown }}
          />
          No forecast for some hours
        </p>
      ) : null}
    </section>
  )
}
