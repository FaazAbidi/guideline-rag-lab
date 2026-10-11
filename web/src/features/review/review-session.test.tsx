import { render, screen } from "@testing-library/react"
import { describe, expect, it, vi } from "vitest"

import { ApiProvider } from "@/lib/api/context"
import { fakeApi, mcqView, progress, task } from "@/test/fixtures"

import { ReviewSession } from "./review-session"

const navigation = vi.hoisted(() => ({ reviewer: null as string | null }))

vi.mock("next/navigation", () => ({
  useParams: () => ({ reviewSet: "pilot" }),
  useSearchParams: () =>
    new URLSearchParams(navigation.reviewer ? { reviewer: navigation.reviewer } : {}),
}))

describe("ReviewSession", () => {
  it("starts the queue for the reviewer in the URL", async () => {
    navigation.reviewer = "anna"
    const api = fakeApi({
      nextTask: vi.fn().mockResolvedValue(task),
      taskView: vi.fn().mockResolvedValue(mcqView),
      progress: vi.fn().mockResolvedValue(progress),
    })
    render(
      <ApiProvider value={api}>
        <ReviewSession />
      </ApiProvider>,
    )
    expect(await screen.findByText(mcqView.question)).toBeInTheDocument()
    expect(api.nextTask).toHaveBeenCalledWith("pilot", "anna")
    expect(screen.getByText("Reviewing as anna")).toBeInTheDocument()
  })

  it("asks for a name when the URL has no reviewer", () => {
    navigation.reviewer = null
    render(
      <ApiProvider value={fakeApi()}>
        <ReviewSession />
      </ApiProvider>,
    )
    expect(screen.getByRole("link", { name: "Choose a reviewer name" })).toHaveAttribute(
      "href",
      "/review",
    )
  })
})
