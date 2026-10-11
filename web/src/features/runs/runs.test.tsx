import { render, screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it, vi } from "vitest"

import { ApiProvider } from "@/lib/api/context"
import { fakeApi, groupSummary, run, trialRow } from "@/test/fixtures"

import { ReportTable } from "./report-table"
import { RunDetail } from "./run-detail"
import { RunList } from "./run-list"

describe("RunList", () => {
  it("links each run to its detail page", async () => {
    const api = fakeApi({ runs: vi.fn().mockResolvedValue([run]) })
    render(
      <ApiProvider value={api}>
        <RunList />
      </ApiProvider>,
    )
    const link = await screen.findByRole("link", { name: run.id })
    expect(link).toHaveAttribute("href", `/runs/${run.id}`)
    expect(screen.getByText("completed")).toBeInTheDocument()
  })
})

describe("ReportTable", () => {
  it("shows group columns, accuracy with its interval and counts", () => {
    render(<ReportTable groups={[groupSummary]} by={["model", "condition"]} />)
    const row = screen.getByRole("row", { name: /qwen3.5-4b/ })
    expect(within(row).getByText("bm25_k5")).toBeInTheDocument()
    expect(within(row).getByText("75.0%")).toBeInTheDocument()
    expect(within(row).getByText("68.6–80.5%")).toBeInTheDocument()
    expect(within(row).getByText("200")).toBeInTheDocument()
  })
})

describe("RunDetail", () => {
  it("loads the report by the chosen grouping and lists trials by outcome", async () => {
    const user = userEvent.setup()
    const api = fakeApi({
      run: vi.fn().mockResolvedValue(run),
      report: vi.fn().mockResolvedValue({ by: ["model", "condition"], groups: [groupSummary] }),
      trials: vi.fn().mockResolvedValue([trialRow]),
    })
    render(
      <ApiProvider value={api}>
        <RunDetail runId={run.id} />
      </ApiProvider>,
    )
    expect(await screen.findByText("75.0%")).toBeInTheDocument()
    expect(api.report).toHaveBeenCalledWith(run.id, { by: "model,condition", judge: "" })
    await user.clear(screen.getByLabelText("Group by"))
    await user.type(screen.getByLabelText("Group by"), "model")
    await user.click(screen.getByRole("button", { name: "Update report" }))
    await waitFor(() =>
      expect(api.report).toHaveBeenLastCalledWith(run.id, { by: "model", judge: "" }),
    )
    expect(screen.getByRole("link", { name: "trial-1" })).toHaveAttribute("href", "/trials/trial-1")
  })
})

describe("ReportTable without judged answers", () => {
  it("shows a dash instead of accuracy and the number of unjudged answers", () => {
    const unjudged = {
      ...groupSummary,
      n: 0,
      correct: 0,
      accuracy: 0,
      ci_low: 0,
      ci_high: 0,
      unjudged: 2,
    }
    render(<ReportTable groups={[unjudged]} by={["model", "condition"]} />)
    const row = screen.getByRole("row", { name: /qwen3.5-4b/ })
    expect(within(row).getAllByText("—")).toHaveLength(2)
    expect(within(row).getByText("2")).toBeInTheDocument()
  })
})
