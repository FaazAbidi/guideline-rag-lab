import { render, screen } from "@testing-library/react"
import { describe, expect, it } from "vitest"

import { trace } from "@/test/fixtures"

import { TraceView } from "./trace-view"

describe("TraceView", () => {
  it("shows the outcome, retrieved chunks, stages, prompt and answer", () => {
    render(<TraceView trace={trace} />)
    expect(screen.getByText("correct")).toBeInTheDocument()
    expect(screen.getAllByText("awmf-053-023@2.2, p. 21–22")).toHaveLength(2)
    expect(screen.getByText("rerank: kept 1, removed 1")).toBeInTheDocument()
    expect(screen.getByText("Frage: Was ist häufig?")).toBeInTheDocument()
    expect(screen.getByText("Antwort: B")).toBeInTheDocument()
    expect(screen.getByText("812 prompt tokens · 2.1 s")).toBeInTheDocument()
  })

  it("shows the error of a failed trial", () => {
    render(
      <TraceView
        trace={{ ...trace, status: "error", completion: null, outcome: null, error: "HTTP 500" }}
      />,
    )
    expect(screen.getByText("HTTP 500")).toBeInTheDocument()
  })
})

describe("TraceView generation stages", () => {
  it("summarises the details of stages after generation", () => {
    const stage = {
      name: "citation",
      stage: "after_generation" as const,
      kept: [],
      removed: [],
      details: { cited: ["c1", "c2"], invalid: [] },
    }
    render(<TraceView trace={{ ...trace, stages: [stage] }} />)
    expect(screen.getByText("citation: cited 2, invalid 0")).toBeInTheDocument()
  })
})
