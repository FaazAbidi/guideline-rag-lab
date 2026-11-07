import type { GroupSummary, ModelInfo } from "@/lib/api/types"

type BarRow = { x: string } & Record<string, string | number | [number, number]>

const toPercent = (value: number) => Math.round(value * 1000) / 10

function unique(values: string[]) {
  return [...new Set(values)]
}

const CONDITION_SLOTS = ["closed_book", "bm25_k5", "dense_k5", "oracle", "oracle_k5", "hybrid_k5"]
const SLOT_COUNT = 8
const TIER_ORDER = ["edge", "mid", "large"]

export function orderSeries(names: string[]) {
  const known = CONDITION_SLOTS.filter((name) => names.includes(name))
  const other = unique(names.filter((name) => !CONDITION_SLOTS.includes(name))).sort()
  return [...known, ...other]
}

export function seriesColors(names: string[]): Record<string, string> {
  const other = orderSeries(names).filter((name) => !CONDITION_SLOTS.includes(name))
  const free = Array.from({ length: SLOT_COUNT }, (_, i) => i).filter(
    (slot) => slot >= CONDITION_SLOTS.length || !names.includes(CONDITION_SLOTS[slot]),
  )
  return Object.fromEntries(
    names.map((name) => {
      const known = CONDITION_SLOTS.indexOf(name)
      const slot = known >= 0 ? known : free[other.indexOf(name)]
      return [name, slot === undefined ? "var(--muted-foreground)" : `var(--series-${slot + 1})`]
    }),
  )
}

export function modelOrder(names: string[], models: Record<string, ModelInfo>) {
  return unique(names).sort((a, b) => {
    const pa = models[a]?.params_b ?? Number.POSITIVE_INFINITY
    const pb = models[b]?.params_b ?? Number.POSITIVE_INFINITY
    return pa - pb || a.localeCompare(b)
  })
}

export function shortLabels(names: string[]): Record<string, string> {
  const strip = (name: string) => name.replace(/-(ollama|llamacpp)$/, "")
  const counts = new Map<string, number>()
  for (const name of unique(names)) counts.set(strip(name), (counts.get(strip(name)) ?? 0) + 1)
  return Object.fromEntries(
    names.map((name) => [name, counts.get(strip(name)) === 1 ? strip(name) : name]),
  )
}

export function groupedBars(groups: GroupSummary[], x: string, series: string) {
  const scored = groups.filter((group) => group.n > 0)
  const rows = new Map<string, BarRow>()
  for (const group of scored) {
    const key = group.group[x]
    const name = group.group[series]
    const row = rows.get(key) ?? { x: key }
    row[name] = toPercent(group.accuracy)
    row[`${name}_ci`] = [
      toPercent(group.accuracy - group.ci_low),
      toPercent(group.ci_high - group.accuracy),
    ]
    rows.set(key, row)
  }
  return { rows: [...rows.values()], series: unique(scored.map((group) => group.group[series])) }
}

type SizeRow = { params: number; model: string } & Record<string, number | string>

export function sizeCurve(groups: GroupSummary[], models: Record<string, ModelInfo>) {
  const scored = groups.filter((group) => group.n > 0)
  const rows = new Map<string, SizeRow>()
  for (const group of scored) {
    const model = group.group.model
    const params = models[model]?.params_b
    if (params == null) continue
    const row = rows.get(model) ?? { params, model }
    row[group.group.condition] = toPercent(group.accuracy)
    rows.set(model, row)
  }
  const sized = [...rows.values()].sort((a, b) => a.params - b.params)
  const skipped = unique(
    scored.map((group) => group.group.model).filter((model) => models[model]?.params_b == null),
  )
  return { series: unique(scored.map((group) => group.group.condition)), rows: sized, skipped }
}

const SIZE_TICKS = [1, 2, 3, 4, 6, 8, 12, 16, 24, 32, 48, 64, 128]

export function sizeTicks(params: number[]) {
  if (params.length === 0) return []
  const low = Math.min(...params)
  const high = Math.max(...params)
  const inside = SIZE_TICKS.filter((tick) => tick >= low * 0.8 && tick <= high * 1.25)
  return inside.length > 0 ? inside : [low, high]
}

export function heatmap(groups: GroupSummary[], rowField: string, columnField: string) {
  const scored = groups.filter((group) => group.n > 0)
  const cells = new Map(
    scored.map((group) => [
      `${group.group[rowField]}\u0000${group.group[columnField]}`,
      group.accuracy,
    ]),
  )
  return {
    rows: unique(scored.map((group) => group.group[rowField])),
    columns: unique(scored.map((group) => group.group[columnField])),
    value: (row: string, column: string) => cells.get(`${row}\u0000${column}`),
  }
}

export function gainRows(groups: GroupSummary[], baseline: string) {
  const scored = groups.filter((group) => group.n > 0)
  const base = new Map(
    scored.filter((g) => g.group.condition === baseline).map((g) => [g.group.model, g.accuracy]),
  )
  const rows = new Map<string, BarRow>()
  for (const group of scored) {
    const reference = base.get(group.group.model)
    if (group.group.condition === baseline || reference === undefined) continue
    const row = rows.get(group.group.model) ?? { x: group.group.model }
    row[group.group.condition] = toPercent(group.accuracy - reference)
    rows.set(group.group.model, row)
  }
  const series = unique(
    scored
      .filter((g) => g.group.condition !== baseline && base.has(g.group.model))
      .map((g) => g.group.condition),
  )
  return { rows: [...rows.values()], series }
}

export function tierSummary(groups: GroupSummary[], models: Record<string, ModelInfo>) {
  const scored = groups.filter((group) => group.n > 0)
  const buckets = new Map<string, Map<string, number[]>>()
  for (const group of scored) {
    const tier = models[group.group.model]?.tier ?? "unknown"
    const byCondition = buckets.get(tier) ?? new Map<string, number[]>()
    const values = byCondition.get(group.group.condition) ?? []
    values.push(group.accuracy)
    byCondition.set(group.group.condition, values)
    buckets.set(tier, byCondition)
  }
  const tiers = [...buckets.keys()].sort(
    (a, b) =>
      (TIER_ORDER.indexOf(a) + 1 || TIER_ORDER.length + 1) -
        (TIER_ORDER.indexOf(b) + 1 || TIER_ORDER.length + 1) || a.localeCompare(b),
  )
  const rows = tiers.map((tier) => {
    const tierModels = unique(
      scored
        .filter((g) => (models[g.group.model]?.tier ?? "unknown") === tier)
        .map((g) => g.group.model),
    )
    const row: BarRow = { x: tier, models: tierModels.length }
    for (const [condition, values] of buckets.get(tier) ?? []) {
      row[condition] = toPercent(values.reduce((sum, v) => sum + v, 0) / values.length)
    }
    return row
  })
  return { rows, series: unique(scored.map((group) => group.group.condition)) }
}
