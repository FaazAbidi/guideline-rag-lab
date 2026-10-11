import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { beforeEach, describe, expect, it, vi } from "vitest"

import { ApiProvider } from "@/lib/api/context"
import { fakeApi, reviewSet } from "@/test/fixtures"

import { ReviewHome } from "./review-home"

describe("ReviewHome", () => {
  beforeEach(() => window.localStorage.clear())

  it("links to a review set with the reviewer's name once it is entered", async () => {
    const user = userEvent.setup()
    const api = fakeApi({ reviewSets: vi.fn().mockResolvedValue([reviewSet]) })
    render(
      <ApiProvider value={api}>
        <ReviewHome />
      </ApiProvider>,
    )
    expect(await screen.findByText("Pilot")).toBeInTheDocument()
    expect(screen.queryByRole("link", { name: "Start reviewing Pilot" })).not.toBeInTheDocument()
    await user.type(screen.getByLabelText("Your name"), "Dr. Müller")
    expect(screen.getByRole("link", { name: "Start reviewing Pilot" })).toHaveAttribute(
      "href",
      "/review/pilot?reviewer=Dr.+M%C3%BCller",
    )
    expect(window.localStorage.getItem("grl.reviewer")).toBe("Dr. Müller")
  })

  it("remembers the reviewer name", async () => {
    window.localStorage.setItem("grl.reviewer", "anna")
    const api = fakeApi({ reviewSets: vi.fn().mockResolvedValue([reviewSet]) })
    render(
      <ApiProvider value={api}>
        <ReviewHome />
      </ApiProvider>,
    )
    expect(await screen.findByDisplayValue("anna")).toBeInTheDocument()
  })

  it("explains how to create a review set when there is none", async () => {
    const api = fakeApi({ reviewSets: vi.fn().mockResolvedValue([]) })
    render(
      <ApiProvider value={api}>
        <ReviewHome />
      </ApiProvider>,
    )
    expect(await screen.findByText(/grl review create/)).toBeInTheDocument()
  })
})
