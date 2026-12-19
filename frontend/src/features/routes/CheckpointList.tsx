import type { Checkpoint } from '../../api/types'
import { LevelChip } from '../../components/LevelChip'
import { formatPrecipitation, formatTenths, formatWind } from '../../lib/format'
import { CAUSE_LABEL, gustAbove } from '../../lib/risk'
import { formatClock, formatWeekday } from '../../lib/time'

const COLUMNS = [
  { name: 'Mile', unit: null },
  { name: 'Arrives', unit: null },
  { name: 'Wind', unit: 'mph' },
  { name: 'Gusts', unit: 'mph' },
  { name: 'Rain', unit: 'in/hr' },
  { name: 'Snow', unit: 'in/hr' },
  { name: 'Risk', unit: null },
]

export function CheckpointList({ checkpoints }: { checkpoints: Checkpoint[] }) {
  return (
    <section aria-label="Checkpoints on the selected route">
      <h2 className="text-sm font-semibold">Checkpoints</h2>
      <table className="mt-2 w-full text-left text-xs tabular-nums md:text-[13px]">
        <thead className="text-xs text-muted">
          <tr>
            {COLUMNS.map(({ name, unit }) => (
              <th
                key={name}
                scope="col"
                className="py-1 pr-1 align-bottom font-medium last:pr-0 md:pr-1.5"
              >
                {name}
                {unit !== null ? <span className="block font-normal">{unit}</span> : null}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {checkpoints.map((checkpoint) => {
            const gust = gustAbove(checkpoint.wind_mph, checkpoint.gust_mph)
            const cause = CAUSE_LABEL[checkpoint.cause]
            return (
              <tr key={checkpoint.index} className="border-t border-line align-top">
                <td className="py-1.5 pr-1 md:pr-1.5">{formatTenths(checkpoint.mile)}</td>
                <td className="py-1.5 pr-1 md:pr-1.5">
                  <span className="block whitespace-nowrap">{formatClock(checkpoint.eta)}</span>
                  <span className="block text-xs text-muted">{formatWeekday(checkpoint.eta)}</span>
                </td>
                <td className="py-1.5 pr-1 md:pr-1.5">{formatWind(checkpoint.wind_mph)}</td>
                <td className="py-1.5 pr-1 md:pr-1.5">
                  {gust !== null ? formatTenths(gust) : null}
                </td>
                <td className="py-1.5 pr-1 md:pr-1.5">
                  {formatPrecipitation(checkpoint.rain_in_hr)}
                </td>
                <td className="py-1.5 pr-1 md:pr-1.5">
                  {formatPrecipitation(checkpoint.snow_in_hr)}
                </td>
                <td className="py-1.5">
                  <LevelChip level={checkpoint.level} />
                  {cause !== null ? (
                    <span className="block text-xs text-muted">{cause}</span>
                  ) : null}
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </section>
  )
}
