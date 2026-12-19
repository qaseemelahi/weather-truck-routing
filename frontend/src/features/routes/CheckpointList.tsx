import type { Checkpoint } from '../../api/types'
import { LevelChip } from '../../components/LevelChip'
import { formatPrecipitation, formatTenths, formatWind } from '../../lib/format'
import { CAUSE_LABEL } from '../../lib/risk'
import { formatEta } from '../../lib/time'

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
              <td className="py-1 pr-2">{formatTenths(checkpoint.mile)}</td>
              <td className="py-1 pr-2 whitespace-nowrap">{formatEta(checkpoint.eta)}</td>
              <td className="py-1 pr-2">{formatWind(checkpoint.wind_mph)}</td>
              <td className="py-1 pr-2">{formatPrecipitation(checkpoint.rain_in_hr)}</td>
              <td className="py-1 pr-2">{formatPrecipitation(checkpoint.snow_in_hr)}</td>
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
