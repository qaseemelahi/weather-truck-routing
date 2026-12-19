import { useMutation, useQueryClient } from '@tanstack/react-query'
import { lazy, Suspense, useEffect, useRef, useState } from 'react'
import { fetchPlan, type ApiError } from './api/client'
import type { Plan, Route, TripRequest } from './api/types'
import { TripForm } from './features/form/TripForm'
import { MapBoundary } from './features/map/MapBoundary'
import { CheckpointList } from './features/routes/CheckpointList'
import { PlanError } from './features/routes/PlanError'
import { RouteCards, RouteCardsLoading } from './features/routes/RouteCards'
import { ForecastPanel } from './features/timeline/ForecastPanel'
import { prefersReducedMotion } from './lib/motion'
import { useHour } from './state/hour'

// The map library is most of the page's weight, so the form is usable before it arrives.
const MapView = lazy(() => import('./features/map/MapView'))

const NO_ROUTES: Route[] = []
const PLAN_KEY = ['plan']

function inWords(plan: Plan): string {
  const found = plan.routes.length === 1 ? '1 route found.' : `${plan.routes.length} routes found.`
  const recommended = plan.routes.find((route) => route.id === plan.recommended_route_id)
  return recommended === undefined
    ? `${found} No route is recommended.`
    : `${found} Recommended: ${recommended.label}. ${plan.recommendation_reason}`
}

export default function App() {
  const [pickedId, setPickedId] = useState<string>()
  const queryClient = useQueryClient()
  const plan = useMutation<Plan, ApiError, TripRequest>({
    mutationKey: PLAN_KEY,
    mutationFn: fetchPlan,
  })
  const results = useRef<HTMLDivElement>(null)

  const routes = plan.data?.routes ?? NO_ROUTES
  const selected = routes.find((route) => route.id === pickedId) ?? routes.at(0)
  const selectedId = selected?.id
  const fieldError = plan.error !== null && plan.error.field !== null ? plan.error : null

  // The results sit below the form, out of sight on a phone and on a short window. Focus goes
  // with them: the button that was pressed is disabled, or gone, while the plan is made.
  useEffect(() => {
    if (!plan.isPending) return
    results.current?.focus({ preventScroll: true })
    results.current?.scrollIntoView({
      block: 'start',
      behavior: prefersReducedMotion() ? 'auto' : 'smooth',
    })
  }, [plan.isPending])

  let announcement = ''
  if (plan.isPending) announcement = 'Finding routes…'
  else if (plan.data !== undefined) announcement = inWords(plan.data)

  function submit(trip: TripRequest) {
    // `plan.isPending` is still false for a second click in the same tick.
    if (queryClient.isMutating({ mutationKey: PLAN_KEY }) > 0) return
    setPickedId(undefined)
    useHour.getState().setHour(0)
    plan.mutate(trip)
  }

  return (
    <div className="flex h-full flex-col-reverse md:flex-row">
      <aside className="relative flex min-h-0 flex-1 flex-col gap-5 overflow-y-auto border-line bg-canvas p-4 md:w-[400px] md:flex-none md:border-r">
        <header>
          <h1 className="text-lg font-semibold">Truck route planner</h1>
          <p className="text-sm text-muted">
            Compare up to three truck routes by the weather on the way.
          </p>
        </header>
        <TripForm onSubmit={submit} busy={plan.isPending} serverError={fieldError} />
        {/* Mounted from the start and only its text changes, so each change is announced. */}
        <p role="status" className="sr-only">
          {announcement}
        </p>
        <div
          ref={results}
          tabIndex={-1}
          role="region"
          aria-label="Results"
          className="flex scroll-mt-4 flex-col gap-5 outline-none"
        >
          {plan.isPending ? <RouteCardsLoading /> : null}
          {plan.error !== null && fieldError === null ? (
            <PlanError error={plan.error} onRetry={() => submit(plan.variables)} />
          ) : null}
          {plan.data !== undefined ? (
            <RouteCards plan={plan.data} selectedId={selectedId} onSelect={setPickedId} />
          ) : null}
          {selected !== undefined ? <CheckpointList checkpoints={selected.checkpoints} /> : null}
        </div>
      </aside>
      <main
        // On a phone the form needs the room until there are routes to look at.
        className={`relative md:h-full md:flex-1 ${plan.isIdle ? 'h-[32dvh]' : 'h-[52dvh]'}`}
      >
        <MapBoundary>
          <Suspense fallback={<p className="p-4 text-sm text-muted">Loading the map…</p>}>
            <MapView
              routes={routes}
              heatmap={plan.data?.heatmap}
              selectedId={selectedId}
              onSelect={setPickedId}
              busy={plan.isPending}
              empty={plan.isIdle}
            />
          </Suspense>
        </MapBoundary>
        {plan.data !== undefined ? (
          <ForecastPanel
            heatmap={plan.data.heatmap}
            departAt={plan.data.depart_at}
            arriveAt={selected?.arrive_at}
          />
        ) : null}
      </main>
    </div>
  )
}
