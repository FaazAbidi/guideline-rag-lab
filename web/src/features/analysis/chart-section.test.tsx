import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it } from "vitest"

import { ChartSection } from "./chart-section"

function setup(expandable = true) {
  render(
    <ChartSection
      title="Accuracy by tier"
      description="Mean accuracy per tier."
      info={<p>Averages all models in each size group.</p>}
      expandable={expandable}
    >
      {(expanded) => <p>{expanded ? "large chart" : "small chart"}</p>}
    </ChartSection>,
  )
}

describe("ChartSection", () => {
  it("explains the chart in plain words from the info button", async () => {
    const user = userEvent.setup()
    setup()
    expect(screen.getByText("small chart")).toBeInTheDocument()
    expect(screen.queryByText("Averages all models in each size group.")).not.toBeInTheDocument()
    await user.click(screen.getByRole("button", { name: "About: Accuracy by tier" }))
    expect(await screen.findByText("Averages all models in each size group.")).toBeInTheDocument()
  })

  it("opens the chart in a full-screen dialog", async () => {
    const user = userEvent.setup()
    setup()
    await user.click(screen.getByRole("button", { name: "Open full screen: Accuracy by tier" }))
    const dialog = await screen.findByRole("dialog")
    expect(dialog).toHaveTextContent("large chart")
    expect(dialog).toHaveTextContent("Averages all models in each size group.")
  })

  it("can leave out the full-screen view", () => {
    setup(false)
    expect(screen.queryByRole("button", { name: /Open full screen/ })).not.toBeInTheDocument()
  })
})
