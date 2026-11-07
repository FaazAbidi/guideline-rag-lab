import { render, screen, within } from "@testing-library/react"
import { describe, expect, it, vi } from "vitest"

import { ApiProvider } from "@/lib/api/context"
import { fakeApi, modelSpecs } from "@/test/fixtures"

import { ModelList } from "./model-list"

describe("ModelList", () => {
  it("groups models by tier in size order", async () => {
    const api = fakeApi({ models: vi.fn().mockResolvedValue([...modelSpecs].reverse()) })
    render(
      <ApiProvider value={api}>
        <ModelList />
      </ApiProvider>,
    )
    const edge = await screen.findByRole("table", { name: "edge models" })
    expect(within(edge).getByText("qwen3.5-4b")).toBeInTheDocument()
    expect(within(edge).getByText("4.7B")).toBeInTheDocument()
    const large = screen.getByRole("table", { name: "large models" })
    expect(within(large).getByText("gemma-4-31b")).toBeInTheDocument()
    const headings = screen.getAllByRole("heading", { level: 3 }).map((h) => h.textContent)
    expect(headings).toEqual(["Edge", "Large"])
  })
})
