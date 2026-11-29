import { render, screen } from "@testing-library/react"
import { describe, expect, it, vi } from "vitest"

import { ApiProvider } from "@/lib/api/context"
import { datasetSummary, fakeApi } from "@/test/fixtures"

import { DatasetList } from "./dataset-list"

describe("DatasetList", () => {
  it("summarises each dataset with splits and evidence mapping", async () => {
    const api = fakeApi({
      datasets: vi.fn().mockResolvedValue([datasetSummary.dataset]),
      datasetSummary: vi.fn().mockResolvedValue(datasetSummary),
    })
    render(
      <ApiProvider value={api}>
        <DatasetList />
      </ApiProvider>,
    )
    expect(await screen.findByText("40 dev · 160 test")).toBeInTheDocument()
    expect(screen.getByText("91.5%")).toBeInTheDocument()
    expect(screen.getByText("evaluation only")).toBeInTheDocument()
    expect(screen.getByText("question_type")).toBeInTheDocument()
  })

  it("explains that cpgQA-DE is pending when no dataset is imported", async () => {
    const api = fakeApi({ datasets: vi.fn().mockResolvedValue([]) })
    render(
      <ApiProvider value={api}>
        <DatasetList />
      </ApiProvider>,
    )
    expect(await screen.findByText(/grl dataset import/)).toBeInTheDocument()
  })
})
