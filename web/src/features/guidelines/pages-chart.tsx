"use client"

import { Bar, BarChart, CartesianGrid, XAxis, YAxis } from "recharts"

import {
  type ChartConfig,
  ChartContainer,
  ChartLegend,
  ChartLegendContent,
  ChartTooltip,
  ChartTooltipContent,
} from "@/components/ui/chart"
import type { GuidelineSummary } from "@/lib/api/types"

const config = {
  pages: { label: "Pages", color: "var(--chart-1)" },
  tables: { label: "Tables", color: "var(--chart-4)" },
} satisfies ChartConfig

export function PagesChart({ guidelines }: { guidelines: GuidelineSummary[] }) {
  const data = guidelines.map(({ guideline, stats }) => ({
    name: guideline.meta.register_no ?? guideline.meta.guideline_id,
    pages: stats.pages,
    tables: stats.tables,
  }))
  return (
    <ChartContainer config={config} className="h-72 w-full">
      <BarChart data={data}>
        <CartesianGrid vertical={false} />
        <XAxis dataKey="name" tickLine={false} axisLine={false} />
        <YAxis tickLine={false} axisLine={false} width={40} />
        <ChartTooltip content={<ChartTooltipContent />} />
        <ChartLegend content={<ChartLegendContent />} />
        <Bar dataKey="pages" fill="var(--color-pages)" radius={3} isAnimationActive={false} />
        <Bar dataKey="tables" fill="var(--color-tables)" radius={3} isAnimationActive={false} />
      </BarChart>
    </ChartContainer>
  )
}
