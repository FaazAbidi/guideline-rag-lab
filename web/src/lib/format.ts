export function percent(value: number) {
  return `${(value * 100).toFixed(1)}%`
}

export function interval(low: number, high: number) {
  return `${(low * 100).toFixed(1)}–${(high * 100).toFixed(1)}%`
}

export function pages(start: number, end: number) {
  return start === end ? `${start}` : `${start}–${end}`
}
