const whole = new Intl.NumberFormat(undefined, { maximumFractionDigits: 0 })
const tenths = new Intl.NumberFormat(undefined, { maximumFractionDigits: 1 })
const thousandths = new Intl.NumberFormat(undefined, { maximumFractionDigits: 3 })

export function formatWhole(value: number): string {
  return whole.format(value)
}

export function formatTenths(value: number): string {
  return tenths.format(value)
}

export function formatWind(mph: number | null): string {
  return mph === null ? 'No forecast' : tenths.format(mph)
}

export function formatPrecipitation(inchesPerHour: number | null): string {
  return inchesPerHour === null ? 'No forecast' : thousandths.format(inchesPerHour)
}
