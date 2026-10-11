import { render, screen } from "@testing-library/react"
import { describe, expect, it, vi } from "vitest"

import { ApiProvider } from "@/lib/api/context"
import { fakeApi, trace } from "@/test/fixtures"

import { TracePage } from "./trace-page"

vi.mock("next/navigation", () => ({ useParams: () => ({ key: "trial-1" }) }))

describe("TracePage", () => {
  it("loads the trace for the key in the URL", async () => {
    const api = fakeApi({ trace: vi.fn().mockResolvedValue(trace) })
    render(
      <ApiProvider value={api}>
        <TracePage />
      </ApiProvider>,
    )
    expect(await screen.findByText("Antwort: B")).toBeInTheDocument()
    expect(api.trace).toHaveBeenCalledWith("trial-1")
  })
})
