type Position = [number, number]

type Stretch = { from_mi: number; to_mi: number }

const EARTH_RADIUS_MI = 3958.8
const toRadians = (degrees: number) => (degrees * Math.PI) / 180

function milesBetween([lonA, latA]: Position, [lonB, latB]: Position): number {
  const halfLat = toRadians(latB - latA) / 2
  const halfLon = toRadians(lonB - lonA) / 2
  const h =
    Math.sin(halfLat) ** 2 +
    Math.cos(toRadians(latA)) * Math.cos(toRadians(latB)) * Math.sin(halfLon) ** 2
  return 2 * EARTH_RADIUS_MI * Math.asin(Math.sqrt(h))
}

/** One line per stretch. Miles become shares of the drawn line, a simplified copy of the route. */
export function cutLine(line: Position[], stretches: Stretch[], routeMiles: number): Position[][] {
  const along = [0]
  for (let i = 1; i < line.length; i++)
    along.push(along[i - 1] + milesBetween(line[i - 1], line[i]))
  const scale = along[along.length - 1] / routeMiles

  let next = 1
  let start = line[0]
  return stretches.map((stretch, index) => {
    const piece = [start]
    const isLast = index === stretches.length - 1
    const end = isLast ? Infinity : stretch.to_mi * scale
    while (next < line.length && along[next] <= end) piece.push(line[next++])
    if (next < line.length && end > along[next - 1]) {
      const share = (end - along[next - 1]) / (along[next] - along[next - 1])
      const [lonA, latA] = line[next - 1]
      const [lonB, latB] = line[next]
      start = [lonA + (lonB - lonA) * share, latA + (latB - latA) * share]
      piece.push(start)
    } else {
      start = line[next - 1]
    }
    return piece
  })
}
