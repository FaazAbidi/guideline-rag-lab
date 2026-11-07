import { render, screen } from "@testing-library/react"
import { describe, expect, it, vi } from "vitest"

import { SidebarProvider } from "@/components/ui/sidebar"

import { AppSidebar } from "./app-sidebar"

vi.mock("next/navigation", () => ({ usePathname: () => "/runs/abc" }))

describe("AppSidebar", () => {
  it("groups the workspace sections and marks the current one", () => {
    render(
      <SidebarProvider>
        <AppSidebar />
      </SidebarProvider>,
    )
    for (const label of [
      "Overview",
      "Guidelines",
      "Indexes",
      "Models",
      "Datasets",
      "Runs",
      "Analysis",
      "Playground",
    ]) {
      expect(screen.getByRole("link", { name: label })).toBeInTheDocument()
    }
    expect(screen.getByRole("link", { name: "Runs" })).toHaveAttribute("data-active")
    expect(screen.getByRole("link", { name: "Overview" })).not.toHaveAttribute("data-active")
  })

  it("collapses to icons instead of disappearing", () => {
    const { container } = render(
      <SidebarProvider defaultOpen={false}>
        <AppSidebar />
      </SidebarProvider>,
    )
    expect(container.querySelector('[data-collapsible="icon"]')).not.toBeNull()
    expect(screen.getByRole("link", { name: "Runs" })).toBeInTheDocument()
  })
})
