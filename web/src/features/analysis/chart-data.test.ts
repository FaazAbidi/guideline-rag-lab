import { describe, expect, it } from "vitest"

import type { GroupSummary } from "@/lib/api/types"

import {
  gainRows,
  groupedBars,
  heatmap,
  modelOrder,
  orderSeries,
  seriesColors,
  shortLabels,
  sizeCurve,
  sizeTicks,
  tierSummary,
} from "./chart-data"

function group(model: string, condition: string, accuracy: number): GroupSummary {
  return {
    group: { model, condition },
    n: 100,
    correct: accuracy * 100,
    wrong: 100 - accuracy * 100,
    abstained: 0,
    invalid: 0,
    errors: 0,
    unjudged: 0,
    unsupported_claims: 0,
    accuracy,
    coverage: 1,
    selective_accuracy: accuracy,
    ci_low: accuracy - 0.1,
    ci_high: accuracy + 0.05,
    mean_latency_s: 1,
  }
}

const groups = [
  group("qwen-4b", "closed", 0.4),
  group("qwen-4b", "bm25", 0.6),
  group("gemma-31b", "closed", 0.55),
  group("gemma-31b", "bm25", 0.8),
]

describe("groupedBars", () => {
  it("pivots groups into one row per x value with a percentage per series and its interval", () => {
    const chart = groupedBars(groups, "model", "condition")
    expect(chart.series).toEqual(["closed", "bm25"])
    expect(chart.rows[0]).toEqual({
      x: "qwen-4b",
      closed: 40,
      closed_ci: [10, 5],
      bm25: 60,
      bm25_ci: [10, 5],
    })
  })

  it("skips groups without scored trials", () => {
    const empty = { ...group("x", "closed", 0), n: 0 }
    expect(groupedBars([empty], "model", "condition").rows).toEqual([])
  })
})

describe("sizeCurve", () => {
  it("orders models by size within each condition and skips models without a size", () => {
    const models = {
      "qwen-4b": { tier: "edge", family: "qwen", params_b: 4.7 },
      "gemma-31b": { tier: "large", family: "gemma", params_b: 31.3 },
    }
    const curve = sizeCurve([...groups, group("unknown", "closed", 0.9)], models)
    expect(curve.series).toEqual(["closed", "bm25"])
    expect(curve.rows).toEqual([
      { params: 4.7, model: "qwen-4b", closed: 40, bm25: 60 },
      { params: 31.3, model: "gemma-31b", closed: 55, bm25: 80 },
    ])
    expect(curve.skipped).toEqual(["unknown"])
  })
})

describe("heatmap", () => {
  it("builds a matrix of accuracies with row and column labels", () => {
    const matrix = heatmap(groups, "model", "condition")
    expect(matrix.rows).toEqual(["qwen-4b", "gemma-31b"])
    expect(matrix.columns).toEqual(["closed", "bm25"])
    expect(matrix.value("gemma-31b", "bm25")).toBe(0.8)
    expect(matrix.value("gemma-31b", "missing")).toBeUndefined()
  })
})

const models = {
  "qwen-4b": { tier: "edge", family: "qwen", params_b: 4.7 },
  "gemma-31b": { tier: "large", family: "gemma", params_b: 31.3 },
}

describe("series colours", () => {
  it("keeps known conditions on fixed slots whichever conditions are present", () => {
    expect(seriesColors(["bm25_k5", "closed_book"])).toEqual({
      bm25_k5: "var(--series-2)",
      closed_book: "var(--series-1)",
    })
    expect(seriesColors(["bm25_k5"]).bm25_k5).toBe("var(--series-2)")
  })

  it("gives unknown conditions free slots in name order", () => {
    const colors = seriesColors(["zeta", "closed_book", "alpha"])
    expect(colors.alpha).toBe("var(--series-2)")
    expect(colors.zeta).toBe("var(--series-3)")
  })

  it("orders known conditions first, then the rest alphabetically", () => {
    expect(orderSeries(["oracle", "zeta", "closed_book", "alpha"])).toEqual([
      "closed_book",
      "oracle",
      "alpha",
      "zeta",
    ])
  })
})

describe("model labels and order", () => {
  it("orders models by size, unknown sizes last", () => {
    expect(modelOrder(["gemma-31b", "mystery", "qwen-4b"], models)).toEqual([
      "qwen-4b",
      "gemma-31b",
      "mystery",
    ])
  })

  it("drops the runtime suffix only while names stay unique", () => {
    expect(shortLabels(["qwen-4b-ollama", "phi-llamacpp"])).toEqual({
      "qwen-4b-ollama": "qwen-4b",
      "phi-llamacpp": "phi",
    })
    expect(shortLabels(["phi-ollama", "phi-llamacpp"])).toEqual({
      "phi-ollama": "phi-ollama",
      "phi-llamacpp": "phi-llamacpp",
    })
  })

  it("puts round size ticks inside the data range", () => {
    expect(sizeTicks([3.7, 3.8, 9.7, 31.3])).toEqual([3, 4, 6, 8, 12, 16, 24, 32])
    expect(sizeTicks([])).toEqual([])
  })
})

describe("gainRows", () => {
  it("subtracts the baseline condition per model in percentage points", () => {
    expect(gainRows(groups, "closed")).toEqual({
      rows: [
        { x: "qwen-4b", bm25: 20 },
        { x: "gemma-31b", bm25: 25 },
      ],
      series: ["bm25"],
    })
  })
})

describe("tierSummary", () => {
  it("averages accuracy over the models in each tier, edge before large", () => {
    const summary = tierSummary([...groups, group("qwen-9b", "closed", 0.5)], {
      ...models,
      "qwen-9b": { tier: "edge", family: "qwen", params_b: 9 },
    })
    expect(summary.rows).toEqual([
      { x: "edge", models: 2, closed: 45, bm25: 60 },
      { x: "large", models: 1, closed: 55, bm25: 80 },
    ])
  })
})
