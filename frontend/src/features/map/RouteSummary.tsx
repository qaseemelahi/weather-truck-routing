import type { Route } from '../../api/types'
import { formatTenths, formatWhole } from '../../lib/format'
import { formatArrival, formatDuration } from '../../lib/time'

export function RouteSummary({ route }: { route: Route }) {
  return (
    <div className="text-sm tabular-nums">
      <p className="font-medium">{route.label}</p>
      <p>
        {formatWhole(route.distance_mi)} mi · {formatDuration(route.duration_s)} driving
      </p>
      {route.avg_risk === null ? (
        <p>No forecast for this route</p>
      ) : (
        <p>
          Severe {formatTenths(route.miles_by_level.severe)} mi · High{' '}
          {formatTenths(route.miles_by_level.high)} mi
        </p>
      )}
      <p className="text-muted">Arrives {formatArrival(route.arrive_at)}</p>
    </div>
  )
}
