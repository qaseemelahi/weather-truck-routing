const MINUTE_MS = 60_000

export function toInputValue(date: Date): string {
  const local = new Date(date.getTime() - date.getTimezoneOffset() * MINUTE_MS)
  return local.toISOString().slice(0, 16)
}

export function formatDuration(seconds: number): string {
  const minutes = Math.round(seconds / 60)
  const hours = Math.floor(minutes / 60)
  return hours === 0 ? `${minutes} min` : `${hours} h ${minutes % 60} min`
}

const arrival = new Intl.DateTimeFormat(undefined, {
  weekday: 'short',
  month: 'short',
  day: 'numeric',
  hour: 'numeric',
  minute: '2-digit',
  timeZoneName: 'short',
})

export function formatArrival(iso: string): string {
  return arrival.format(new Date(iso))
}

const clock = new Intl.DateTimeFormat(undefined, { hour: 'numeric', minute: '2-digit' })
const weekday = new Intl.DateTimeFormat(undefined, { weekday: 'short' })

export function formatClock(iso: string): string {
  return clock.format(new Date(iso))
}

export function formatWeekday(iso: string): string {
  return weekday.format(new Date(iso))
}

export const HOUR_MS = 60 * MINUTE_MS

export function timeAtHour(startIso: string, hour: number): Date {
  return new Date(new Date(startIso).getTime() + hour * HOUR_MS)
}

const forecastHour = new Intl.DateTimeFormat(undefined, {
  weekday: 'short',
  month: 'short',
  day: 'numeric',
  hour: 'numeric',
  timeZoneName: 'short',
})

export function formatForecastHour(startIso: string, hour: number): string {
  return forecastHour.format(timeAtHour(startIso, hour))
}

export function hoursLater(hours: number): string {
  if (hours === 0) return 'departure hour'
  return hours === 1 ? '1 hour later' : `${hours} hours later`
}
