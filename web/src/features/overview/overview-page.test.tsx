import { render, screen, within } from "@testing-library/react"
import { describe, expect, it, vi } from "vitest"

import { ApiProvider } from "@/lib/api/context"
import { fakeApi, overview, run } from "@/test/fixtures"

import { OverviewPage } from "./overview-page"

function setup() {
  const api = fakeApi({
    overview: vi.fn().mockResolvedValue(overview),
    runs: vi.fn().mockResolvedValue([run]),
  })
  render(
    <ApiProvider value={api}>
      <OverviewPage />
    </ApiProvider>,
  )
}

describe("OverviewPage", () => {
  it("summarises the workspace in stat cards", async () => {
    setup()
    expect(await screen.findByText("1,743 pages")).toBeInTheDocument()
    expect(screen.getByText("5 edge · 4 mid · 4 large")).toBeInTheDocument()
    expect(screen.getByText("1 bm25 · 1 dense")).toBeInTheDocument()
    expect(screen.getByText("2,600 trials")).toBeInTheDocument()
  })

  it("shows benchmark readiness with completed and open steps", async () => {
    setup()
    const checklist = await screen.findByRole("list", { name: "Benchmark readiness" })
    expect(within(checklist).getByText("Guidelines imported").closest("li")).toHaveAttribute(
      "data-done",
      "true",
    )
    expect(within(checklist).getByText("Benchmark imported").closest("li")).toHaveAttribute(
      "data-done",
      "false",
    )
    expect(screen.getByText("1 of 2 steps done")).toBeInTheDocument()
  })

  it("links recent runs", async () => {
    setup()
    expect(await screen.findByRole("link", { name: run.id })).toHaveAttribute(
      "href",
      `/runs/${run.id}`,
    )
  })
})
