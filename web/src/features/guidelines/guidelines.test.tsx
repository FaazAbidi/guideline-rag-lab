import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it, vi } from "vitest"

import { ApiProvider } from "@/lib/api/context"
import { fakeApi, guidelineSummary } from "@/test/fixtures"

import { GuidelineDetail } from "./guideline-detail"
import { GuidelineList } from "./guideline-list"

describe("GuidelineList", () => {
  it("lists guidelines with extraction statistics and links", async () => {
    const api = fakeApi({ guidelines: vi.fn().mockResolvedValue([guidelineSummary]) })
    render(
      <ApiProvider value={api}>
        <GuidelineList />
      </ApiProvider>,
    )
    const link = await screen.findByRole("link", { name: "Brustschmerz" })
    expect(link).toHaveAttribute("href", "/guidelines/awmf-053-023%402.2")
    expect(screen.getByRole("row", { name: /Brustschmerz/ })).toHaveTextContent("71")
    expect(screen.getByText("43")).toBeInTheDocument()
    expect(screen.getByText("1 guidelines · 71 pages · 43 tables")).toBeInTheDocument()
    const external = screen.getByRole("link", {
      name: "Open Brustschmerz in the guideline register",
    })
    expect(external).toHaveAttribute(
      "href",
      "https://register.awmf.org/de/leitlinien/detail/053-023",
    )
    expect(external).toHaveAttribute("target", "_blank")
    expect(external).toHaveAttribute("rel", "noreferrer")
  })
})

describe("GuidelineDetail", () => {
  it("shows metadata and pages through the extracted text", async () => {
    const user = userEvent.setup()
    const api = fakeApi({
      guideline: vi.fn().mockResolvedValue(guidelineSummary),
      guidelinePage: vi.fn((key: string, page: number) =>
        Promise.resolve({ key, page, pages: 71, text: `Text der Seite ${page}` }),
      ),
    })
    render(
      <ApiProvider value={api}>
        <GuidelineDetail guidelineKey="awmf-053-023@2.2" />
      </ApiProvider>,
    )
    expect(await screen.findByText("Text der Seite 1")).toBeInTheDocument()
    expect(screen.getByText("general_medicine")).toBeInTheDocument()
    expect(screen.getByRole("link", { name: "Guideline page" })).toHaveAttribute(
      "href",
      "https://register.awmf.org/de/leitlinien/detail/053-023",
    )
    expect(screen.getByRole("link", { name: "PDF" })).toHaveAttribute(
      "href",
      "https://register.awmf.org/assets/guidelines/053-023l.pdf",
    )
    await user.click(screen.getByRole("button", { name: "Next page" }))
    expect(await screen.findByText("Text der Seite 2")).toBeInTheDocument()
    expect(screen.getByText("Page 2 of 71")).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "Previous page" })).toBeEnabled()
  })
})
