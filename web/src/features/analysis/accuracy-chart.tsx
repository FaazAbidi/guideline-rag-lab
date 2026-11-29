"use client"

import { Bar, BarChart, CartesianGrid, ErrorBar, XAxis, YAxis } from "recharts"

import {
  type ChartConfig,
  ChartContainer,
  ChartLegend,
  ChartLegendContent,
  ChartTooltip,
  ChartTooltipContent,
} from "@/components/ui/chart"
import type { GroupSummary, ModelInfo } from "@/lib/api/types"

import { groupedBars, modelOrder, orderSeries, seriesColors, shortLabels } from "./chart-data"

const ROW_HEIGHT = 18

export function AccuracyChart({
  groups,
  models = {},
  expanded = false,
}: {
  groups: GroupSummary[]
  models?: Record<string, ModelInfo>
  expanded?: boolean
}) {
  const chart = groupedBars(groups, "model", "condition")
  const series = orderSeries(chart.series)
  const colors = seriesColors(series)
  const order = modelOrder(
    chart.rows.map((row) => row.x),
    models,
  )
  const labels = shortLabels(order)
  const rows = order.map((model) => ({
    ...chart.rows.find((row) => row.x === model),
    label: labels[model],
  }))
  const config = Object.fromEntries(
    series.map((name) => [name, { label: name, color: colors[name] }]),
  ) satisfies ChartConfig
  const height = Math.max(240, rows.length * series.length * (expanded ? 26 : ROW_HEIGHT) + 80)

  return (
    <ChartContainer config={config} className="w-full" style={{ height }}>
      <BarChart data={rows} layout="vertical" barCategoryGap="18%" barGap={2}>
        <CartesianGrid horizontal={false} />
        <XAxis type="number" domain={[0, 100]} tickLine={false} axisLine={false} unit="%" />
        <YAxis
          type="category"
          dataKey="label"
          tickLine={false}
          axisLine={false}
          width={170}
          interval={0}
        />
        <ChartTooltip content={<ChartTooltipContent />} />
        <ChartLegend itemSorter={null} verticalAlign="top" content={<ChartLegendContent />} />
        {series.map((name) => (
          <Bar
            key={name}
            dataKey={name}
            fill={`var(--color-${name})`}
            radius={[0, 4, 4, 0]}
            isAnimationActive={false}
          >
            <ErrorBar
              dataKey={`${name}_ci`}
              direction="x"
              width={3}
              strokeWidth={1}
              stroke="var(--muted-foreground)"
            />
          </Bar>
        ))}
      </BarChart>
    </ChartContainer>
  )
}
