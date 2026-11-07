"use client"

import {
  BarChart3,
  BookOpen,
  Boxes,
  Cpu,
  Database,
  FlaskConical,
  LayoutDashboard,
  Microscope,
  Play,
} from "lucide-react"
import Link from "next/link"
import { usePathname } from "next/navigation"
import { Suspense } from "react"

import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
} from "@/components/ui/sidebar"

const sections = [
  {
    label: "Workspace",
    items: [
      { href: "/", label: "Overview", icon: LayoutDashboard },
      { href: "/guidelines", label: "Guidelines", icon: BookOpen },
      { href: "/indexes", label: "Indexes", icon: Boxes },
      { href: "/models", label: "Models", icon: Cpu },
      { href: "/datasets", label: "Datasets", icon: Database },
    ],
  },
  {
    label: "Experiments",
    items: [
      { href: "/runs", label: "Runs", icon: FlaskConical },
      { href: "/analysis", label: "Analysis", icon: BarChart3 },
      { href: "/playground", label: "Playground", icon: Play },
    ],
  },
]

function isActive(pathname: string, href: string) {
  return href === "/" ? pathname === "/" : pathname === href || pathname.startsWith(`${href}/`)
}

function NavMenu({ pathname }: { pathname: string }) {
  return sections.map((section) => (
    <SidebarGroup key={section.label}>
      <SidebarGroupLabel>{section.label}</SidebarGroupLabel>
      <SidebarGroupContent>
        <SidebarMenu>
          {section.items.map((item) => (
            <SidebarMenuItem key={item.href}>
              <SidebarMenuButton
                isActive={isActive(pathname, item.href)}
                tooltip={item.label}
                render={<Link href={item.href} />}
              >
                <item.icon />
                <span>{item.label}</span>
              </SidebarMenuButton>
            </SidebarMenuItem>
          ))}
        </SidebarMenu>
      </SidebarGroupContent>
    </SidebarGroup>
  ))
}

function ActiveNavMenu() {
  return <NavMenu pathname={usePathname()} />
}

export function AppSidebar() {
  return (
    <Sidebar collapsible="icon">
      <SidebarHeader className="flex-row items-center gap-3 px-4 py-5 group-data-[collapsible=icon]:px-2">
        <Microscope className="size-5 shrink-0" aria-hidden />
        <div className="min-w-0 group-data-[collapsible=icon]:hidden">
          <p className="text-base font-semibold tracking-tight">Guideline RAG Lab</p>
          <p className="text-xs text-muted-foreground">Thesis workspace</p>
        </div>
      </SidebarHeader>
      <SidebarContent>
        <Suspense fallback={<NavMenu pathname="" />}>
          <ActiveNavMenu />
        </Suspense>
      </SidebarContent>
      <SidebarFooter className="px-4 py-4 text-xs text-muted-foreground group-data-[collapsible=icon]:hidden">
        Research use only. Not for clinical decisions.
      </SidebarFooter>
    </Sidebar>
  )
}
