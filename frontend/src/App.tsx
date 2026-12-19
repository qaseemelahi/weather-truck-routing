import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { ApiError, fetchPlan } from './api/client'
import type { Route, TripRequest } from './api/types'
import { TripForm } from './features/form/TripForm'
import { MapView } from './features/map/MapView'
import { CheckpointList } from './features/routes/CheckpointList'
import { RouteCards, RouteCardsLoading } from './features/routes/RouteCards'
import { ForecastPanel } from './features/timeline/ForecastPanel'
import { useHour } from './state/hour'

const NO_ROUTES: Route[] = []
const PLAN_KEY = ['plan']

export default function App() {
  const [pickedId, setPickedId] = useState<string>()
  const queryClient = useQueryClient()
  const plan = useMutation({ mutationKey: PLAN_KEY, mutationFn: fetchPlan })

  const routes = plan.data?.routes ?? NO_ROUTES
  const selected = routes.find((route) => route.id === pickedId) ?? routes.at(0)
  const selectedId = selected?.id
  const fieldError = plan.error instanceof ApiError && plan.error.field !== null ? plan.error : null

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
        {plan.isPending ? <RouteCardsLoading /> : null}
        {plan.isError && fieldError === null ? (
          <div role="alert" className="rounded-ui border border-danger/30 bg-surface p-3">
            <p className="text-sm text-danger">{plan.error.message}</p>
            <button
              type="button"
              onClick={() => submit(plan.variables)}
              className="press mt-2 rounded-ui border border-line px-3 py-1.5 text-sm font-medium"
            >
              Retry
            </button>
          </div>
        ) : null}
        {plan.data !== undefined ? (
          <RouteCards plan={plan.data} selectedId={selectedId} onSelect={setPickedId} />
        ) : null}
        {selected !== undefined ? <CheckpointList checkpoints={selected.checkpoints} /> : null}
      </aside>
      <main className="relative h-[55dvh] md:h-full md:flex-1">
        <MapView
          routes={routes}
          heatmap={plan.data?.heatmap}
          selectedId={selectedId}
          onSelect={setPickedId}
          busy={plan.isPending}
        />
        {plan.data !== undefined ? <ForecastPanel heatmap={plan.data.heatmap} /> : null}
      </main>
    </div>
  )
}
