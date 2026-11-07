"use client"

import { CartesianGrid, Scatter, ScatterChart, XAxis, YAxis, ZAxis } from "recharts"

import {
  type ChartConfig,
  ChartContainer,
  ChartTooltip,
  ChartTooltipContent,
} from "@/components/ui/chart"
import type { GroupSummary, ModelInfo } from "@/lib/api/types"

import { groupedBars, modelOrder, orderSeries, seriesColors, shortLabels } from "./chart-data"

export function ProfileChart({
  groups,
  models,
  expanded = false,
}: {
  groups: GroupSummary[]
  models: Record<string, ModelInfo>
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
  const config = Object.fromEntries(
    series.map((name) => [name, { label: name, color: colors[name] }]),
  ) satisfies ChartConfig
  const points = (name: string) =>
    order.flatMap((model) => {
      const value = chart.rows.find((row) => row.x === model)?.[name]
      return typeof value === "number"
        ? [{ model: labels[model], accuracy: value, condition: name }]
        : []
    })

  return (
    <div className="space-y-2">
      <ul className="flex flex-wrap justify-center gap-x-4 gap-y-1 text-xs" aria-label="Conditions">
        {series.map((name) => (
          <li key={name} className="flex items-center gap-1.5">
            <span className="size-2.5 rounded-full" style={{ backgroundColor: colors[name] }} />
            {name}
          </li>
        ))}
      </ul>
      <ChartContainer
        config={config}
        className="w-full"
        style={{ height: order.length * (expanded ? 44 : 30) + 60 }}
      >
        <ScatterChart margin={{ right: 12 }}>
          <CartesianGrid horizontal={false} />
          <XAxis
            type="number"
            dataKey="accuracy"
            domain={[0, 100]}
            tickLine={false}
            axisLine={false}
            unit="%"
          />
          <YAxis
            type="category"
            dataKey="model"
            allowDuplicatedCategory={false}
            reversed
            tickLine={false}
            axisLine={false}
            width={170}
            interval={0}
          />
          <ZAxis range={[90, 90]} />
          <ChartTooltip
            cursor={false}
            content={
              <ChartTooltipContent
                labelFormatter={(_, payload) => payload[0]?.payload.model}
                formatter={(_, __, item) => `${item.payload.condition}: ${item.payload.accuracy}%`}
              />
            }
          />
          {series.map((name) => (
            <Scatter
              key={name}
              name={name}
              dataKey="accuracy"
              data={points(name)}
              fill={`var(--color-${name})`}
              stroke="var(--background)"
              strokeWidth={2}
              isAnimationActive={false}
            />
          ))}
        </ScatterChart>
      </ChartContainer>
    </div>
  )
}
