import { useEffect, useRef, useState, type FormEvent } from 'react'
import type { ApiError } from '../../api/client'
import { INTERVALS_MI, type Place, type TripRequest } from '../../api/types'
import { HOUR_MS, toInputValue } from '../../lib/time'
import { PlaceInput, type PlaceField } from './PlaceInput'

const FORECAST_DAYS = 14
const MAX_LOAD_LB = 80_000
const LOAD_PICKS_LB = [20_000, 30_000, 40_000, 45_000]
const PICK_A_PLACE = 'Pick a place from the list.'

const CHICAGO: Place = { label: 'Chicago, Illinois', lat: 41.8756, lon: -87.6244 }
const EXAMPLES: Place[] = [
  { label: 'Milwaukee, Wisconsin', lat: 43.0386, lon: -87.9091 },
  { label: 'Denver, Colorado', lat: 39.7392, lon: -104.9849 },
]

const FIELDS = ['origin', 'destination', 'depart_at', 'load_lb'] as const
type Field = (typeof FIELDS)[number]

type Props = {
  onSubmit: (trip: TripRequest) => void
  busy: boolean
  serverError: ApiError | null
}

const EMPTY_PLACE: PlaceField = { text: '', place: null }
const inputClass =
  'min-h-11 w-full rounded-ui border border-edge bg-surface px-3 text-sm aria-invalid:border-danger'

export function TripForm({ onSubmit, busy, serverError }: Props) {
  const [now] = useState(() => new Date())
  const [origin, setOrigin] = useState(EMPTY_PLACE)
  const [destination, setDestination] = useState(EMPTY_PLACE)
  const [departAt, setDepartAt] = useState(() => toInputValue(new Date(now.getTime() + HOUR_MS)))
  const [loadLb, setLoadLb] = useState('40000')
  const [intervalMi, setIntervalMi] = useState<TripRequest['interval_mi']>(25)
  const [missing, setMissing] = useState<Partial<Record<Field, string>>>({})
  const [dismissed, setDismissed] = useState<ApiError | null>(null)

  const form = useRef<HTMLFormElement>(null)

  // The page and the focus have moved down to the results by the time the server refuses a
  // field.
  useEffect(() => {
    if (serverError === null) return
    form.current?.querySelector<HTMLElement>('[aria-invalid=true]')?.focus()
    form.current?.querySelector('[role=alert]')?.scrollIntoView({ block: 'center' })
  }, [serverError])

  const shownError = serverError === dismissed ? null : serverError
  const serverField = shownError?.field?.split('.')[0]
  const errorFor = (field: Field) =>
    missing[field] ?? (serverField === field ? shownError?.message : undefined)
  const otherError = FIELDS.some((field) => field === serverField) ? undefined : shownError?.message

  function clearErrors(...fields: Field[]) {
    const cleared = Object.fromEntries(fields.map((field) => [field, undefined]))
    setMissing((current) => ({ ...current, ...cleared }))
    if (fields.some((field) => field === serverField)) setDismissed(serverError)
  }

  function submit(event: FormEvent) {
    event.preventDefault()
    if (origin.place === null || destination.place === null) {
      setMissing({
        origin: origin.place === null ? PICK_A_PLACE : undefined,
        destination: destination.place === null ? PICK_A_PLACE : undefined,
      })
      return
    }
    setMissing({})
    onSubmit({
      origin: origin.place,
      destination: destination.place,
      depart_at: new Date(departAt).toISOString(),
      load_lb: Number(loadLb),
      interval_mi: intervalMi,
    })
  }

  function changeLoad(text: string) {
    setLoadLb(text)
    clearErrors('load_lb')
  }

  function swap() {
    setOrigin(destination)
    setDestination(origin)
    clearErrors('origin', 'destination')
  }

  function fillExample(place: Place) {
    setOrigin({ text: CHICAGO.label, place: CHICAGO })
    setDestination({ text: place.label, place })
    clearErrors('origin', 'destination')
  }

  return (
    <form ref={form} onSubmit={submit} className="flex flex-col gap-4">
      <div className="flex flex-col gap-2">
        <PlaceInput
          label="Origin"
          field={origin}
          onChange={(field) => {
            setOrigin(field)
            clearErrors('origin')
          }}
          error={errorFor('origin')}
        />
        <button
          type="button"
          onClick={swap}
          className="press min-h-11 self-end text-sm font-medium text-accent underline-offset-2 hover:underline"
        >
          Swap origin and destination
        </button>
        <PlaceInput
          label="Destination"
          field={destination}
          onChange={(field) => {
            setDestination(field)
            clearErrors('destination')
          }}
          error={errorFor('destination')}
        />
        <p className="text-sm text-muted">
          Try Chicago to{' '}
          {EXAMPLES.map((place, index) => (
            <span key={place.label}>
              {index > 0 ? ' or ' : null}
              <button
                type="button"
                onClick={() => fillExample(place)}
                className="inline-flex min-h-11 items-center font-medium text-accent underline-offset-2 hover:underline"
              >
                {place.label.split(',')[0]}
              </button>
            </span>
          ))}
          .
        </p>
      </div>

      <div>
        <label htmlFor="depart-at" className="mb-1 block text-sm font-medium">
          Departure (your local time)
        </label>
        <input
          id="depart-at"
          type="datetime-local"
          required
          value={departAt}
          min={toInputValue(now)}
          max={toInputValue(new Date(now.getTime() + FORECAST_DAYS * 24 * HOUR_MS))}
          onChange={(event) => {
            setDepartAt(event.target.value)
            clearErrors('depart_at')
          }}
          {...describedBy('depart-at', errorFor('depart_at'))}
          className={inputClass}
        />
        <FieldError id="depart-at-error" message={errorFor('depart_at')} />
      </div>

      <div>
        <label htmlFor="load-lb" className="mb-1 block text-sm font-medium">
          Load weight (lb)
        </label>
        <input
          id="load-lb"
          type="number"
          required
          min={0}
          max={MAX_LOAD_LB}
          value={loadLb}
          onChange={(event) => changeLoad(event.target.value)}
          {...describedBy('load-lb', errorFor('load_lb'))}
          className={inputClass}
        />
        <div className="mt-2 flex gap-2">
          {LOAD_PICKS_LB.map((pick) => (
            <button
              key={pick}
              type="button"
              aria-pressed={pick === Number(loadLb)}
              onClick={() => changeLoad(String(pick))}
              className="press min-h-11 min-w-11 rounded-ui border border-edge bg-surface px-3 text-sm aria-pressed:border-accent aria-pressed:bg-accent-soft"
            >
              {pick / 1000}k
            </button>
          ))}
        </div>
        <FieldError id="load-lb-error" message={errorFor('load_lb')} />
      </div>

      <fieldset>
        <legend className="mb-1 text-sm font-medium">Weather checkpoint every</legend>
        <div className="grid grid-cols-3 rounded-ui border border-edge bg-surface p-1">
          {INTERVALS_MI.map((miles) => (
            <label
              key={miles}
              className="cursor-pointer rounded-[5px] py-3 text-center text-sm has-checked:bg-accent has-checked:font-medium has-checked:text-white has-focus-visible:outline-2 has-focus-visible:outline-accent"
            >
              <input
                type="radio"
                name="interval-mi"
                className="sr-only"
                checked={miles === intervalMi}
                onChange={() => setIntervalMi(miles)}
              />
              {miles} miles
            </label>
          ))}
        </div>
      </fieldset>

      <FieldError message={otherError} />
      <button
        type="submit"
        disabled={busy}
        className="press min-h-11 rounded-ui bg-accent px-4 text-sm font-semibold text-white disabled:opacity-60"
      >
        {busy ? 'Finding routes…' : 'Find routes'}
      </button>
    </form>
  )
}

function describedBy(id: string, error: string | undefined) {
  return { 'aria-invalid': error !== undefined, 'aria-describedby': error && `${id}-error` }
}

function FieldError({ id, message }: { id?: string; message: string | undefined }) {
  return message === undefined ? null : (
    <p id={id} role="alert" className="mt-1 text-sm text-danger">
      {message}
    </p>
  )
}
