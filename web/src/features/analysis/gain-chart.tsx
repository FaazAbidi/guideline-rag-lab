"use client"

import { Bar, BarChart, CartesianGrid, ReferenceLine, XAxis, YAxis } from "recharts"

import {
  type ChartConfig,
  ChartContainer,
  ChartLegend,
  ChartLegendContent,
  ChartTooltip,
  ChartTooltipContent,
} from "@/components/ui/chart"
import type { GroupSummary, ModelInfo } from "@/lib/api/types"

import { gainRows, modelOrder, orderSeries, seriesColors, shortLabels } from "./chart-data"

export function GainChart({
  groups,
  models,
  baseline,
  expanded = false,
}: {
  groups: GroupSummary[]
  models: Record<string, ModelInfo>
  baseline: string
  expanded?: boolean
}) {
  const gains = gainRows(groups, baseline)
  if (gains.rows.length === 0) {
    return (
      <p className="text-sm text-muted-foreground">
        No model has results for {baseline} and another condition.
      </p>
    )
  }
  const series = orderSeries(gains.series)
  const colors = seriesColors(orderSeries([baseline, ...gains.series]))
  const order = modelOrder(
    gains.rows.map((row) => row.x),
    models,
  )
  const labels = shortLabels(order)
  const rows = order.map((model) => ({
    ...gains.rows.find((row) => row.x === model),
    label: labels[model],
  }))
  const config = Object.fromEntries(
    series.map((name) => [name, { label: name, color: colors[name] }]),
  ) satisfies ChartConfig

  return (
    <ChartContainer
      config={config}
      className="w-full"
      style={{ height: Math.max(220, rows.length * series.length * (expanded ? 22 : 14) + 80) }}
    >
      <BarChart data={rows} layout="vertical" barCategoryGap="18%" barGap={2}>
        <CartesianGrid horizontal={false} />
        <XAxis type="number" tickLine={false} axisLine={false} unit=" pp" />
        <YAxis
          type="category"
          dataKey="label"
          tickLine={false}
          axisLine={false}
          width={170}
          interval={0}
        />
        <ReferenceLine x={0} stroke="var(--muted-foreground)" />
        <ChartTooltip content={<ChartTooltipContent />} />
        <ChartLegend itemSorter={null} verticalAlign="top" content={<ChartLegendContent />} />
        {series.map((name) => (
          <Bar
            key={name}
            dataKey={name}
            fill={`var(--color-${name})`}
            radius={4}
            isAnimationActive={false}
          />
        ))}
      </BarChart>
    </ChartContainer>
  )
}
