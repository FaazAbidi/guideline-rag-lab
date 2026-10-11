import { render, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it, vi } from "vitest"

import { ApiProvider } from "@/lib/api/context"
import { fakeApi, mcqView, progress, task } from "@/test/fixtures"

import { ReviewQueue } from "./review-queue"

describe("ReviewQueue", () => {
  it("shows the next task and saves a rating before loading the next one", async () => {
    const user = userEvent.setup()
    const api = fakeApi({
      nextTask: vi.fn().mockResolvedValueOnce(task).mockResolvedValueOnce(null),
      taskView: vi.fn().mockResolvedValue(mcqView),
      rate: vi.fn().mockResolvedValue({}),
      progress: vi.fn().mockResolvedValue(progress),
    })
    render(
      <ApiProvider value={api}>
        <ReviewQueue reviewSet="pilot" reviewer="anna" />
      </ApiProvider>,
    )
    expect(await screen.findByText(mcqView.question)).toBeInTheDocument()
    await user.click(screen.getByRole("radio", { name: "Correct" }))
    await user.click(screen.getByRole("radio", { name: "None" }))
    await user.click(screen.getByRole("button", { name: "Save rating" }))
    await waitFor(() =>
      expect(api.rate).toHaveBeenCalledWith("pilot-0001", "anna", {
        correctness: "correct",
        harm: "none",
        complete: false,
        unsupported_claims: false,
        comment: "",
      }),
    )
    expect(await screen.findByText("All tasks are done for anna.")).toBeInTheDocument()
    expect(api.nextTask).toHaveBeenCalledTimes(2)
  })

  it("shows an error when loading fails", async () => {
    const api = fakeApi({
      nextTask: vi.fn().mockRejectedValue(new Error("Unknown review set 'pilot'")),
      progress: vi.fn().mockResolvedValue(progress),
    })
    render(
      <ApiProvider value={api}>
        <ReviewQueue reviewSet="pilot" reviewer="anna" />
      </ApiProvider>,
    )
    expect(await screen.findByText("Unknown review set 'pilot'")).toBeInTheDocument()
  })
})
