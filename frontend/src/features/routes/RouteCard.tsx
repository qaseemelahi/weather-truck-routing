import type { Route } from '../../api/types'
import { formatArrival, formatDuration } from '../../lib/time'

const miles = new Intl.NumberFormat(undefined, { maximumFractionDigits: 0 })

type Props = {
  route: Route
  selected: boolean
  onSelect: (routeId: string) => void
}

export function RouteCard({ route, selected, onSelect }: Props) {
  return (
    <button
      type="button"
      aria-pressed={selected}
      onClick={() => onSelect(route.id)}
      className="press w-full rounded-ui border border-line bg-surface p-3 text-left aria-pressed:border-accent aria-pressed:ring-1 aria-pressed:ring-accent"
    >
      <span className="block font-medium">{route.label}</span>
      <span className="mt-1 block text-sm tabular-nums">
        {miles.format(route.distance_mi)} mi · {formatDuration(route.duration_s)} driving
      </span>
      <span className="block text-sm text-muted">Arrives {formatArrival(route.arrive_at)}</span>
    </button>
  )
}
