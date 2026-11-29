import { render, screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it, vi } from "vitest"

import { ApiProvider } from "@/lib/api/context"
import { fakeApi, groupSummary, run } from "@/test/fixtures"

import { AnalysisPage } from "./analysis-page"

const second = { ...run, id: "20261021-mitigations-def", name: "mitigations" }
const baseline = {
  ...groupSummary,
  group: { model: "qwen3.5-4b", condition: "closed_book" },
  accuracy: 0.5,
  ci_low: 0.43,
  ci_high: 0.57,
}
const report = {
  by: ["model", "condition"],
  groups: [baseline, groupSummary],
  models: { "qwen3.5-4b": { tier: "edge", family: "qwen", params_b: 4.7 } },
}
const comparison = {
  a: "closed_book",
  b: "bm25_k5",
  by: ["model"],
  comparisons: [
    {
      group: { model: "qwen3.5-4b" },
      pairs: 200,
      accuracy_a: 0.5,
      accuracy_b: 0.75,
      difference: 0.25,
      only_a: 10,
      only_b: 60,
      p_value: 0.0001,
    },
  ],
}

function setup() {
  const api = fakeApi({
    runs: vi.fn().mockResolvedValue([run, second]),
    judges: vi.fn().mockResolvedValue(["claude-opus-5-5"]),
    analysisReport: vi.fn().mockResolvedValue(report),
    analysisCompare: vi.fn().mockResolvedValue(comparison),
  })
  render(
    <ApiProvider value={api}>
      <AnalysisPage />
    </ApiProvider>,
  )
  return api
}

describe("AnalysisPage", () => {
  it("analyses all runs by default and shows the accuracy heatmap", async () => {
    const api = setup()
    const heatmap = await screen.findByRole("table", { name: "Accuracy heatmap" })
    expect(api.analysisReport).toHaveBeenCalledWith({
      runs: [run.id, second.id],
      by: "model,condition",
      judge: "claude-opus-5-5",
    })
    expect(within(heatmap).getByText("50.0%")).toBeInTheDocument()
    expect(within(heatmap).getByText("75.0%")).toBeInTheDocument()
  })

  it("restricts the analysis to the selected runs", async () => {
    const user = userEvent.setup()
    const api = setup()
    await user.click(await screen.findByRole("checkbox", { name: second.id }))
    await waitFor(() =>
      expect(api.analysisReport).toHaveBeenLastCalledWith({
        runs: [run.id],
        by: "model,condition",
        judge: "claude-opus-5-5",
      }),
    )
  })

  it("selects test-split runs by default and switches with the presets", async () => {
    const user = userEvent.setup()
    const dev = { ...run, config: { split: "dev" } }
    const test = { ...second, config: { split: "test" } }
    const api = fakeApi({
      runs: vi.fn().mockResolvedValue([dev, test]),
      judges: vi.fn().mockResolvedValue(["claude-opus-5-5"]),
      analysisReport: vi.fn().mockResolvedValue(report),
      analysisCompare: vi.fn().mockResolvedValue(comparison),
    })
    render(
      <ApiProvider value={api}>
        <AnalysisPage />
      </ApiProvider>,
    )
    await screen.findByRole("table", { name: "Accuracy heatmap" })
    expect(api.analysisReport).toHaveBeenLastCalledWith(
      expect.objectContaining({ runs: [test.id] }),
    )
    await user.click(screen.getByRole("button", { name: /Dev split/ }))
    await waitFor(() =>
      expect(api.analysisReport).toHaveBeenLastCalledWith(
        expect.objectContaining({ runs: [dev.id] }),
      ),
    )
    await user.click(screen.getByRole("button", { name: "None" }))
    expect(await screen.findByText("Select at least one run.")).toBeInTheDocument()
  })

  it("compares a mitigation against its baseline with paired tests", async () => {
    const user = userEvent.setup()
    const api = setup()
    await screen.findByRole("table", { name: "Accuracy heatmap" })
    await user.selectOptions(screen.getByLabelText("Baseline"), "closed_book")
    await user.selectOptions(screen.getByLabelText("Compared with"), "bm25_k5")
    await waitFor(() =>
      expect(api.analysisCompare).toHaveBeenLastCalledWith({
        runs: [run.id, second.id],
        a: "closed_book",
        b: "bm25_k5",
        by: "model",
        judge: "claude-opus-5-5",
      }),
    )
    const effects = await screen.findByRole("table", { name: "Paired comparison" })
    expect(within(effects).getByText("+25.0 pp")).toBeInTheDocument()
    expect(within(effects).getByText("< 0.001")).toBeInTheDocument()
  })
})
