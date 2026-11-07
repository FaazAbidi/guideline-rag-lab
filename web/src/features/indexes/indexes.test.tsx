import { render, screen } from "@testing-library/react"
import { describe, expect, it, vi } from "vitest"

import { ApiProvider } from "@/lib/api/context"
import { fakeApi, indexRecord } from "@/test/fixtures"

import { IndexList } from "./index-list"

describe("IndexList", () => {
  it("shows each index with retriever, chunking settings and chunk count", async () => {
    const api = fakeApi({
      indexes: vi.fn().mockResolvedValue([indexRecord]),
      index: vi.fn().mockResolvedValue({
        index: indexRecord,
        chunks_per_guideline: { "awmf-053-023@2.2": 3142 },
      }),
    })
    render(
      <ApiProvider value={api}>
        <IndexList />
      </ApiProvider>,
    )
    expect(await screen.findByText("0f0c031b6ebcd2a5")).toBeInTheDocument()
    expect(screen.getByText("bm25")).toBeInTheDocument()
    expect(screen.getByText("500 tokens · 50 overlap · cl100k_base")).toBeInTheDocument()
    expect(screen.getByText("3,142 chunks")).toBeInTheDocument()
  })

  it("explains how to build an index when there is none", async () => {
    const api = fakeApi({ indexes: vi.fn().mockResolvedValue([]) })
    render(
      <ApiProvider value={api}>
        <IndexList />
      </ApiProvider>,
    )
    expect(await screen.findByText(/grl index build/)).toBeInTheDocument()
  })
})
