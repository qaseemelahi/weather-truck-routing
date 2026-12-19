import type { Route } from '../../api/types'
import { LevelChip } from '../../components/LevelChip'
import { formatTenths, formatWhole } from '../../lib/format'
import { LEVEL_COLOR } from '../../lib/risk'
import { formatArrival, formatDuration } from '../../lib/time'

type Props = {
  route: Route
  selected: boolean
  recommendedBecause: string | null
  onSelect: (routeId: string) => void
}

export function RouteCard({ route, selected, recommendedBecause, onSelect }: Props) {
  const byLevel = route.miles_by_level
  return (
    <button
      type="button"
      aria-pressed={selected}
      onClick={() => onSelect(route.id)}
      className="press w-full rounded-ui border border-line bg-surface p-3 text-left aria-pressed:border-accent aria-pressed:ring-1 aria-pressed:ring-accent"
    >
      <span className="flex items-center justify-between gap-2">
        <span className="font-medium">{route.label}</span>
        <Badge route={route} recommended={recommendedBecause !== null} />
      </span>
      <span className="mt-1 block text-sm tabular-nums">
        {formatWhole(route.distance_mi)} mi · {formatDuration(route.duration_s)} driving
      </span>
      <span className="block text-sm text-muted">Arrives {formatArrival(route.arrive_at)}</span>
      <span aria-hidden="true" className="mt-2 flex h-2 overflow-hidden rounded-full">
        {route.segments.map((segment) => (
          <span
            key={segment.from_mi}
            style={{
              flexGrow: segment.to_mi - segment.from_mi,
              backgroundColor: LEVEL_COLOR[segment.level],
            }}
          />
        ))}
      </span>
      <span className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm tabular-nums">
        <span className="flex items-center gap-1.5">
          Worst <LevelChip level={route.worst_level} />
        </span>
        <span>Severe {formatTenths(byLevel.severe)} mi</span>
        <span>High {formatTenths(byLevel.high)} mi</span>
        {route.avg_risk !== null ? (
          <span>Average risk {route.avg_risk.toFixed(2)} of 4</span>
        ) : null}
      </span>
      {byLevel.no_travel > 0 ? (
        <span className="mt-1 block text-sm text-danger">
          {formatTenths(byLevel.no_travel)} mi in No travel conditions
        </span>
      ) : null}
      {byLevel.unknown > 0 ? (
        <span className="mt-1 block text-sm text-muted">
          No forecast for {formatTenths(byLevel.unknown)} mi
        </span>
      ) : null}
      {recommendedBecause !== null ? (
        <span className="mt-1 block text-sm text-accent">{recommendedBecause}</span>
      ) : null}
    </button>
  )
}

function Badge({ route, recommended }: { route: Route; recommended: boolean }) {
  if (recommended) {
    return (
      <span className="rounded-ui bg-accent px-2 py-0.5 text-xs font-medium text-white">
        Recommended
      </span>
    )
  }
  if (route.status === 'no_travel') {
    return (
      <span className="rounded-ui bg-danger px-2 py-0.5 text-xs font-medium text-white">
        Do not travel
      </span>
    )
  }
  return <span className="text-xs text-muted">#{route.rank}</span>
}
