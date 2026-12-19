import type { Checkpoint } from '../../api/types'
import { LevelChip } from '../../components/LevelChip'
import { formatPrecipitation, formatTenths, formatWind } from '../../lib/format'
import { CAUSE_LABEL, gustAbove } from '../../lib/risk'
import { formatArrival } from '../../lib/time'

function withUnit(reading: string, value: number | null, unit: string): string {
  return value === null ? reading : `${reading} ${unit}`
}

export function CheckpointPopup({ checkpoint }: { checkpoint: Checkpoint }) {
  const cause = CAUSE_LABEL[checkpoint.cause]
  const gust = gustAbove(checkpoint.wind_mph, checkpoint.gust_mph)
  const { wind_mph: wind, rain_in_hr: rain, snow_in_hr: snow } = checkpoint
  return (
    <div className="pr-4 text-sm tabular-nums">
      <p className="font-medium">Mile {formatTenths(checkpoint.mile)}</p>
      <p className="text-muted">Arrives {formatArrival(checkpoint.eta)}</p>
      <p className="mt-1.5">
        <LevelChip level={checkpoint.level} />
        {cause !== null ? <span className="text-muted"> · {cause}</span> : null}
      </p>
      <dl className="mt-1.5 grid grid-cols-[auto_1fr] gap-x-3">
        <dt className="text-muted">Wind</dt>
        <dd>
          {withUnit(formatWind(wind), wind, 'mph')}
          {gust !== null ? `, gusts to ${formatTenths(gust)}` : null}
        </dd>
        <dt className="text-muted">Rain</dt>
        <dd>{withUnit(formatPrecipitation(rain), rain, 'in/hr')}</dd>
        <dt className="text-muted">Snow</dt>
        <dd>{withUnit(formatPrecipitation(snow), snow, 'in/hr')}</dd>
      </dl>
    </div>
  )
}
