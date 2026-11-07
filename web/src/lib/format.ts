const integer = new Intl.NumberFormat("en-US")

export function count(value: number) {
  return integer.format(value)
}

export function percent(value: number) {
  return `${(value * 100).toFixed(1)}%`
}

export function interval(low: number, high: number) {
  return `${(low * 100).toFixed(1)}–${(high * 100).toFixed(1)}%`
}

export function pages(start: number, end: number) {
  return start === end ? `${start}` : `${start}–${end}`
}

export function breakdown(counts: Record<string, number>, order: string[] = []) {
  const keys = [
    ...order.filter((key) => key in counts),
    ...Object.keys(counts).filter((key) => !order.includes(key)),
  ]
  return keys.map((key) => `${counts[key]} ${key}`).join(" · ")
}

export function dateTime(value: string) {
  return new Date(value).toLocaleString("en-GB", { dateStyle: "medium", timeStyle: "short" })
}

export function duration(start: string, end: string | null) {
  if (!end) return "running"
  const minutes = Math.round((new Date(end).getTime() - new Date(start).getTime()) / 60000)
  return minutes < 60 ? `${minutes} min` : `${(minutes / 60).toFixed(1)} h`
}

export function signedPoints(difference: number) {
  const points = difference * 100
  return `${points >= 0 ? "+" : ""}${points.toFixed(1)} pp`
}

export function pValue(value: number) {
  return value < 0.001 ? "< 0.001" : value.toFixed(3)
}
