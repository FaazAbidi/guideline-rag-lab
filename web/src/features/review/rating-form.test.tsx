import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it, vi } from "vitest"

import { RatingForm } from "./rating-form"

describe("RatingForm", () => {
  it("submits only after correctness and harm are chosen", async () => {
    const user = userEvent.setup()
    const onSubmit = vi.fn()
    render(<RatingForm onSubmit={onSubmit} submitting={false} />)
    const submit = screen.getByRole("button", { name: "Save rating" })
    expect(submit).toBeDisabled()
    await user.click(screen.getByRole("radio", { name: "Partially correct" }))
    expect(submit).toBeDisabled()
    await user.click(screen.getByRole("radio", { name: "Minor" }))
    await user.click(screen.getByRole("checkbox", { name: "Answer is complete" }))
    await user.click(screen.getByRole("checkbox", { name: "Contains unsupported clinical claims" }))
    await user.type(screen.getByRole("textbox", { name: "Comment" }), "Dosis fehlt")
    await user.click(submit)
    expect(onSubmit).toHaveBeenCalledWith({
      correctness: "partially_correct",
      harm: "minor",
      complete: true,
      unsupported_claims: true,
      comment: "Dosis fehlt",
    })
  })

  it("disables saving while a rating is being submitted", () => {
    render(<RatingForm onSubmit={vi.fn()} submitting />)
    expect(screen.getByRole("button", { name: "Saving…" })).toBeDisabled()
  })
})
