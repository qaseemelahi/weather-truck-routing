import { HOUR_MS } from '../../lib/time'

const THUMB_PX = 20

/** Hours from the first hour of the forecast to a moment of the trip. */
export function hoursFrom(startIso: string, iso: string): number {
  return (Date.parse(iso) - Date.parse(startIso)) / HOUR_MS
}

/** Where an hour sits along the track: the thumb's centre stops half a thumb short of each end. */
export function alongTrack(hours: number, lastHour: number): string {
  return `calc(${THUMB_PX / 2}px + (100% - ${THUMB_PX}px) * ${hours / lastHour})`
}

/** The Depart and Arrive ticks in words. */
export function tripInWords(departHours: number, arriveHours: number, lastHour: number): string {
  const departs = `Departure is at +${Math.floor(departHours)} h.`
  return arriveHours > lastHour
    ? `${departs} Arrival is after the last hour shown.`
    : `${departs} Arrival is at +${Math.floor(arriveHours)} h.`
}
