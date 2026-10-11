import { render, screen, within } from "@testing-library/react"
import { describe, expect, it } from "vitest"

import { mcqView } from "@/test/fixtures"

import { TaskCard } from "./task-card"

describe("TaskCard", () => {
  it("shows the question, options with the model's choice and the correct option", () => {
    render(<TaskCard view={mcqView} />)
    expect(screen.getByText(mcqView.question)).toBeInTheDocument()
    const options = screen.getByRole("list", { name: "Options" })
    expect(within(options).getByText("3 Monate").closest("li")).toHaveAttribute(
      "data-chosen",
      "true",
    )
    expect(within(options).getByText("6 Monate").closest("li")).toHaveAttribute(
      "data-correct",
      "true",
    )
    expect(screen.getByText("Task 1 of 2")).toBeInTheDocument()
  })

  it("shows the model answer, reference answer and guideline evidence", () => {
    render(<TaskCard view={mcqView} />)
    expect(screen.getByText("Antwort: A")).toBeInTheDocument()
    expect(screen.getByText("6 Monate", { selector: "[data-slot=reference]" })).toBeInTheDocument()
    expect(screen.getByText("sechs Monate")).toBeInTheDocument()
    expect(screen.getByText("awmf-032-010ol@3.1, p. 88")).toBeInTheDocument()
  })

  it("omits the options list for open answers", () => {
    render(<TaskCard view={{ ...mcqView, options: null, chosen: null, correct_option: null }} />)
    expect(screen.queryByRole("list", { name: "Options" })).not.toBeInTheDocument()
  })
})
