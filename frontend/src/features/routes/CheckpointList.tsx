import type { Checkpoint } from '../../api/types'
import { CAUSE_LABEL } from '../../lib/risk'
import { formatEta } from '../../lib/time'
import { LevelChip } from './LevelChip'

const mile = new Intl.NumberFormat(undefined, { maximumFractionDigits: 1 })
const wind = new Intl.NumberFormat(undefined, { maximumFractionDigits: 1 })
const perHour = new Intl.NumberFormat(undefined, { maximumFractionDigits: 3 })

function reading(value: number | null, format: Intl.NumberFormat): string {
  return value === null ? 'n/a' : format.format(value)
}

export function CheckpointList({ checkpoints }: { checkpoints: Checkpoint[] }) {
  return (
    <section aria-label="Checkpoints on the selected route">
      <h2 className="text-sm font-semibold">Checkpoints</h2>
      <table className="mt-2 w-full text-left text-sm tabular-nums">
        <thead className="text-xs text-muted">
          <tr>
            <th scope="col" className="py-1 pr-2 font-medium">
              Mile
            </th>
            <th scope="col" className="py-1 pr-2 font-medium">
              Arrives
            </th>
            <th scope="col" className="py-1 pr-2 font-medium">
              Wind mph
            </th>
            <th scope="col" className="py-1 pr-2 font-medium">
              Rain in/hr
            </th>
            <th scope="col" className="py-1 pr-2 font-medium">
              Snow in/hr
            </th>
            <th scope="col" className="py-1 font-medium">
              Risk
            </th>
          </tr>
        </thead>
        <tbody>
          {checkpoints.map((checkpoint) => (
            <tr key={checkpoint.index} className="border-t border-line">
              <td className="py-1 pr-2">{mile.format(checkpoint.mile)}</td>
              <td className="py-1 pr-2 whitespace-nowrap">{formatEta(checkpoint.eta)}</td>
              <td className="py-1 pr-2">{reading(checkpoint.wind_mph, wind)}</td>
              <td className="py-1 pr-2">{reading(checkpoint.rain_in_hr, perHour)}</td>
              <td className="py-1 pr-2">{reading(checkpoint.snow_in_hr, perHour)}</td>
              <td className="py-1">
                <LevelChip level={checkpoint.level} />
                {CAUSE_LABEL[checkpoint.cause] !== null ? (
                  <span className="text-muted"> · {CAUSE_LABEL[checkpoint.cause]}</span>
                ) : null}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  )
}
