import { useQuery } from '@tanstack/react-query'
import { useId, useState, type KeyboardEvent } from 'react'
import { searchPlaces } from '../../api/client'
import type { Place } from '../../api/types'
import { useDebounced } from '../../lib/useDebounced'

const DEBOUNCE_MS = 300
const MIN_QUERY_LENGTH = 2

export type PlaceField = { text: string; place: Place | null }

type Props = {
  label: string
  field: PlaceField
  onChange: (field: PlaceField) => void
  error: string | undefined
}

export function PlaceInput({ label, field, onChange, error }: Props) {
  const id = useId()
  const [focused, setFocused] = useState(false)
  const [activeIndex, setActiveIndex] = useState(0)

  const text = field.text.trim()
  const query = useDebounced(text, DEBOUNCE_MS)
  const searching = field.place === null && query.length >= MIN_QUERY_LENGTH && query === text
  const { data: places = [], isError } = useQuery({
    queryKey: ['places', query],
    queryFn: ({ signal }) => searchPlaces(query, signal),
    enabled: searching,
    staleTime: Infinity,
  })
  const open = focused && searching && places.length > 0
  const message = error ?? (isError && focused ? 'Place search is not responding.' : undefined)

  function pick(place: Place) {
    onChange({ text: place.label, place })
  }

  function onKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (!open) {
      if (event.key === 'ArrowDown') setFocused(true)
      return
    }
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault()
      const step = event.key === 'ArrowDown' ? 1 : -1
      setActiveIndex((activeIndex + step + places.length) % places.length)
    } else if (event.key === 'Enter') {
      event.preventDefault()
      pick(places[Math.min(activeIndex, places.length - 1)])
    } else if (event.key === 'Escape') {
      setFocused(false)
    }
  }

  return (
    <div className="relative">
      <label htmlFor={id} className="mb-1 block text-sm font-medium">
        {label}
      </label>
      <input
        id={id}
        type="text"
        role="combobox"
        autoComplete="off"
        placeholder="City, state"
        aria-expanded={open}
        aria-controls={`${id}-list`}
        aria-activedescendant={open ? `${id}-option-${activeIndex}` : undefined}
        aria-invalid={message !== undefined}
        aria-describedby={message === undefined ? undefined : `${id}-error`}
        value={field.text}
        onChange={(event) => {
          setActiveIndex(0)
          setFocused(true)
          onChange({ text: event.target.value, place: null })
        }}
        onFocus={() => setFocused(true)}
        onBlur={() => setFocused(false)}
        onKeyDown={onKeyDown}
        className="min-h-11 w-full rounded-ui border border-edge bg-surface px-3 text-sm placeholder:text-muted aria-invalid:border-danger"
      />
      {open ? (
        <ul
          id={`${id}-list`}
          role="listbox"
          className="absolute z-10 mt-1 w-full overflow-hidden rounded-ui border border-line bg-surface py-1 shadow-lg"
        >
          {places.map((place, index) => (
            <li
              key={place.label}
              id={`${id}-option-${index}`}
              role="option"
              aria-selected={index === activeIndex}
              // Keeps focus in the input, so the list is still open when the click lands.
              onMouseDown={(event) => event.preventDefault()}
              onClick={() => pick(place)}
              onMouseEnter={() => setActiveIndex(index)}
              className="cursor-pointer px-3 py-3 text-sm aria-selected:bg-accent-soft"
            >
              {place.label}
            </li>
          ))}
        </ul>
      ) : null}
      {message === undefined ? null : (
        <p id={`${id}-error`} role="alert" className="mt-1 text-sm text-danger">
          {message}
        </p>
      )}
    </div>
  )
}
