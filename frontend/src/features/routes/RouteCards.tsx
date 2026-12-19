import type { Plan } from '../../api/types'
import { RouteCard } from './RouteCard'

type Props = {
  plan: Plan
  selectedId: string | undefined
  onSelect: (routeId: string) => void
}

export function RouteCards({ plan, selectedId, onSelect }: Props) {
  const withForecast = plan.routes.filter((route) => route.avg_risk !== null).length
  return (
    <section aria-label="Routes" className="flex flex-col gap-2">
      <h2 className="text-sm font-semibold">
        {withForecast === plan.routes.length ? 'Routes, safest first' : 'Routes'}
      </h2>
      {plan.warnings.map((warning) =>
        warning.code === 'no_travel' ? (
          <p
            key={warning.code}
            role="alert"
            className="rounded-ui border border-danger/30 bg-danger-soft px-3 py-2 text-sm font-medium text-danger"
          >
            {warning.message}
          </p>
        ) : (
          <p key={warning.code} className="rounded-ui bg-warn-soft px-3 py-2 text-sm text-warn">
            {warning.message}
          </p>
        ),
      )}
      {plan.routes.map((route) => (
        <RouteCard
          key={route.id}
          route={route}
          selected={route.id === selectedId}
          recommendedBecause={
            route.id === plan.recommended_route_id ? plan.recommendation_reason : null
          }
          ranked={withForecast > 0}
          onSelect={onSelect}
        />
      ))}
    </section>
  )
}

export function RouteCardsLoading() {
  return (
    <div className="flex flex-col gap-2" aria-hidden="true">
      <div className="h-5 w-36 rounded-ui bg-line/60 motion-safe:animate-pulse" />
      {[0, 1, 2].map((card) => (
        <div key={card} className="h-[176px] rounded-ui bg-line/60 motion-safe:animate-pulse" />
      ))}
    </div>
  )
}
