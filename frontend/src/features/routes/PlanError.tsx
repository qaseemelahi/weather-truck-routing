import type { ApiError } from '../../api/client'

type Props = {
  error: ApiError
  onRetry: () => void
}

/** A trip the router cannot drive is fixed in the form; anything else may work next time. */
export function PlanError({ error, onRetry }: Props) {
  const tripCannotBeRouted = error.code === 'no_route'
  return (
    <div role="alert" className="rounded-ui border border-danger/30 bg-surface p-3">
      <p className="text-sm text-danger">{error.message}</p>
      {tripCannotBeRouted ? (
        <p className="mt-1 text-sm text-muted">Change the origin or destination above.</p>
      ) : (
        <button
          type="button"
          onClick={onRetry}
          className="press mt-2 min-h-11 rounded-ui border border-edge px-4 text-sm font-medium"
        >
          Try again
        </button>
      )}
    </div>
  )
}
