import { render, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it, vi } from "vitest"

import { ApiProvider } from "@/lib/api/context"
import { fakeApi, trace } from "@/test/fixtures"

import { Playground } from "./playground"

const models = [{ name: "qwen3.5-4b", tier: "edge", family: "qwen", locality: "local" as const }]
const indexes = [
  {
    id: "0f0c031b",
    chunk_count: 3142,
    spec: { corpus: "cpgqa-de-10", retriever: { name: "bm25" } },
  },
]

function setup(overrides = {}) {
  const api = fakeApi({
    models: vi.fn().mockResolvedValue(models),
    indexes: vi.fn().mockResolvedValue(indexes),
    ask: vi.fn().mockResolvedValue(trace),
    ...overrides,
  })
  render(
    <ApiProvider value={api}>
      <Playground />
    </ApiProvider>,
  )
  return api
}

describe("Playground", () => {
  it("asks a free question with retrieval and mitigations and shows the trace", async () => {
    const user = userEvent.setup()
    const api = setup()
    await screen.findByRole("option", { name: "qwen3.5-4b" })
    await user.selectOptions(screen.getByLabelText("Index"), "0f0c031b")
    await user.clear(screen.getByLabelText("Top k"))
    await user.type(screen.getByLabelText("Top k"), "3")
    await user.click(screen.getByRole("checkbox", { name: "rerank" }))
    await user.type(screen.getByLabelText("Question"), "Wie lange dauert die Chemotherapie?")
    await user.click(screen.getByRole("button", { name: "Ask" }))
    await waitFor(() =>
      expect(api.ask).toHaveBeenCalledWith({
        model: "qwen3.5-4b",
        question: "Wie lange dauert die Chemotherapie?",
        index: "0f0c031b",
        top_k: 3,
        mitigations: [{ name: "rerank" }],
      }),
    )
    expect(await screen.findByText("Antwort: B")).toBeInTheDocument()
  })

  it("asks a dataset item when an item id is given", async () => {
    const user = userEvent.setup()
    const api = setup()
    await screen.findByRole("option", { name: "qwen3.5-4b" })
    await user.type(screen.getByLabelText("Dataset"), "cpgqa-de")
    await user.type(screen.getByLabelText("Item id"), "17")
    await user.selectOptions(screen.getByLabelText("Answer format"), "mcq6")
    await user.click(screen.getByRole("button", { name: "Ask" }))
    await waitFor(() =>
      expect(api.ask).toHaveBeenCalledWith({
        model: "qwen3.5-4b",
        dataset: "cpgqa-de",
        item: "17",
        format: "mcq6",
        top_k: 5,
        mitigations: [],
      }),
    )
  })

  it("shows errors from the server", async () => {
    const user = userEvent.setup()
    setup({ ask: vi.fn().mockRejectedValue(new Error("Unknown model 'x'")) })
    await screen.findByRole("option", { name: "qwen3.5-4b" })
    await user.type(screen.getByLabelText("Question"), "?")
    await user.click(screen.getByRole("button", { name: "Ask" }))
    expect(await screen.findByText("Unknown model 'x'")).toBeInTheDocument()
  })
})
