import { render, screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it, vi } from "vitest"

import { ApiProvider } from "@/lib/api/context"
import { fakeApi, groupSummary, run, runSummary, trialRow } from "@/test/fixtures"

import { ReportTable } from "./report-table"
import { RunDetail } from "./run-detail"
import { RunList } from "./run-list"

describe("RunList", () => {
  it("links each run to its detail page with its status", async () => {
    const api = fakeApi({ runs: vi.fn().mockResolvedValue([run]) })
    render(
      <ApiProvider value={api}>
        <RunList />
      </ApiProvider>,
    )
    expect(await screen.findByRole("link", { name: run.id })).toHaveAttribute(
      "href",
      `/runs/${run.id}`,
    )
    expect(screen.getByText("completed")).toBeInTheDocument()
    expect(screen.getByText("5 min")).toBeInTheDocument()
  })

  it("explains how to start a run when there is none", async () => {
    const api = fakeApi({ runs: vi.fn().mockResolvedValue([]) })
    render(
      <ApiProvider value={api}>
        <RunList />
      </ApiProvider>,
    )
    expect(await screen.findByText(/grl run start/)).toBeInTheDocument()
  })
})

describe("ReportTable", () => {
  it("shows group columns, accuracy with its interval and counts", () => {
    render(<ReportTable groups={[groupSummary]} by={["model", "condition"]} />)
    const row = screen.getByRole("row", { name: /qwen3.5-4b/ })
    expect(within(row).getByText("bm25_k5")).toBeInTheDocument()
    expect(within(row).getByText("75.0%")).toBeInTheDocument()
    expect(within(row).getByText("68.6–80.5%")).toBeInTheDocument()
  })

  it("shows a dash instead of accuracy for unjudged open answers", () => {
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
  })
})

describe("RunDetail", () => {
  function setup(judges: string[] = []) {
    const api = fakeApi({
      runSummary: vi.fn().mockResolvedValue(runSummary),
      judges: vi.fn().mockResolvedValue(judges),
      report: vi.fn().mockResolvedValue({ by: ["model", "condition"], groups: [groupSummary] }),
      trials: vi.fn().mockResolvedValue([trialRow]),
    })
    render(
      <ApiProvider value={api}>
        <RunDetail runId={run.id} />
      </ApiProvider>,
    )
    return api
  }

  it("shows progress, the report and trials", async () => {
    setup()
    expect(await screen.findByText("90 of 100 trials done")).toBeInTheDocument()
    expect(screen.getByText("4 failed · 6 pending")).toBeInTheDocument()
    expect(await screen.findByText("75.0%")).toBeInTheDocument()
    expect(screen.getByRole("link", { name: "trial-1" })).toHaveAttribute("href", "/trials/trial-1")
  })

  it("filters trials by outcome", async () => {
    const user = userEvent.setup()
    const api = setup()
    await screen.findByRole("link", { name: "trial-1" })
    await user.selectOptions(screen.getByLabelText("Outcome"), "wrong")
    await waitFor(() =>
      expect(api.trials).toHaveBeenLastCalledWith(run.id, { outcome: "wrong", judge: "" }),
    )
  })

  it("scores open answers with the run's judge and can switch it off", async () => {
    const user = userEvent.setup()
    const api = setup(["claude-opus-5-5"])
    await screen.findByText("75.0%")
    expect(api.report).toHaveBeenCalledWith(run.id, {
      by: "model,condition",
      judge: "claude-opus-5-5",
    })
    await user.selectOptions(screen.getByLabelText("Judge"), "")
    await waitFor(() =>
      expect(api.report).toHaveBeenLastCalledWith(run.id, { by: "model,condition", judge: "" }),
    )
  })
})
