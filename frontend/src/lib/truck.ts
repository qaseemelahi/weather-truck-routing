import type { Route } from '../api/types'
import { cutLine } from './cutLine'

/** Where the truck is on the route at a time in milliseconds: at the start before it
 *  leaves, at the end once it has arrived, and by the checkpoint times in between. */
export function truckPosition(route: Route, at: number): [number, number] {
  const stops = route.checkpoints
  const times = stops.map((stop) => Date.parse(stop.eta))
  const next = times.findIndex((time) => time > at)
  let mile = route.distance_mi
  if (next === 0) mile = 0
  else if (next > 0) {
    const share = (at - times[next - 1]) / (times[next] - times[next - 1])
    mile = stops[next - 1].mile + share * (stops[next].mile - stops[next - 1].mile)
  }
  const [driven] = cutLine(
    route.geometry,
    [
      { from_mi: 0, to_mi: mile },
      { from_mi: mile, to_mi: route.distance_mi },
    ],
    route.distance_mi,
  )
  return driven[driven.length - 1]
}
