"use client"

import { Bar, BarChart, CartesianGrid, LabelList, XAxis, YAxis } from "recharts"

import {
  type ChartConfig,
  ChartContainer,
  ChartLegend,
  ChartLegendContent,
  ChartTooltip,
  ChartTooltipContent,
} from "@/components/ui/chart"
import type { GroupSummary, ModelInfo } from "@/lib/api/types"

import { orderSeries, seriesColors, tierSummary } from "./chart-data"

export function TierChart({
  groups,
  models,
  expanded = false,
}: {
  groups: GroupSummary[]
  models: Record<string, ModelInfo>
  expanded?: boolean
}) {
  const summary = tierSummary(groups, models)
  const series = orderSeries(summary.series)
  const colors = seriesColors(series)
  const rows = summary.rows.map((row) => ({ ...row, label: `${row.x} (${row.models} models)` }))
  const config = Object.fromEntries(
    series.map((name) => [name, { label: name, color: colors[name] }]),
  ) satisfies ChartConfig

  return (
    <ChartContainer config={config} className={expanded ? "h-[65vh] w-full" : "h-80 w-full"}>
      <BarChart data={rows} barCategoryGap="22%" barGap={2} margin={{ top: 16 }}>
        <CartesianGrid vertical={false} />
        <XAxis dataKey="label" tickLine={false} axisLine={false} />
        <YAxis domain={[0, 100]} tickLine={false} axisLine={false} width={44} unit="%" />
        <ChartTooltip content={<ChartTooltipContent />} />
        <ChartLegend itemSorter={null} content={<ChartLegendContent />} />
        {series.map((name) => (
          <Bar
            key={name}
            dataKey={name}
            fill={`var(--color-${name})`}
            radius={[4, 4, 0, 0]}
            isAnimationActive={false}
          >
            <LabelList
              dataKey={name}
              position="top"
              className="fill-muted-foreground"
              fontSize={10}
              formatter={(value) => `${Math.round(Number(value))}`}
            />
          </Bar>
        ))}
      </BarChart>
    </ChartContainer>
  )
}
