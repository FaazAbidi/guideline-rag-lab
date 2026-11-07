"use client"

import { CartesianGrid, Line, LineChart, XAxis, YAxis } from "recharts"

import {
  type ChartConfig,
  ChartContainer,
  ChartLegend,
  ChartLegendContent,
  ChartTooltip,
  ChartTooltipContent,
} from "@/components/ui/chart"
import type { GroupSummary, ModelInfo } from "@/lib/api/types"

import { orderSeries, seriesColors, shortLabels, sizeCurve, sizeTicks } from "./chart-data"

export function SizeCurveChart({
  groups,
  models,
  expanded = false,
}: {
  groups: GroupSummary[]
  models: Record<string, ModelInfo>
  expanded?: boolean
}) {
  const curve = sizeCurve(groups, models)
  const series = orderSeries(curve.series)
  const colors = seriesColors(series)
  const labels = shortLabels(curve.rows.map((row) => row.model))
  const config = Object.fromEntries(
    series.map((name) => [name, { label: name, color: colors[name] }]),
  ) satisfies ChartConfig

  return (
    <div className="space-y-2">
      <ChartContainer config={config} className={expanded ? "h-[65vh] w-full" : "h-80 w-full"}>
        <LineChart data={curve.rows} margin={{ right: 12 }}>
          <CartesianGrid vertical={false} />
          <XAxis
            dataKey="params"
            type="number"
            scale="log"
            domain={[(min: number) => min * 0.9, (max: number) => max * 1.1]}
            ticks={sizeTicks(curve.rows.map((row) => row.params))}
            tickLine={false}
            axisLine={false}
            tickFormatter={(value: number) => `${value}B`}
          />
          <YAxis domain={[0, 100]} tickLine={false} axisLine={false} width={44} unit="%" />
          <ChartTooltip
            content={
              <ChartTooltipContent
                labelFormatter={(_, payload) => {
                  const row = payload[0]?.payload
                  return row ? `${labels[row.model]} · ${row.params}B` : ""
                }}
              />
            }
          />
          <ChartLegend itemSorter={null} content={<ChartLegendContent />} />
          {series.map((name) => (
            <Line
              key={name}
              dataKey={name}
              connectNulls
              isAnimationActive={false}
              stroke={`var(--color-${name})`}
              strokeWidth={2}
              dot={{
                r: 4,
                strokeWidth: 2,
                stroke: "var(--background)",
                fill: `var(--color-${name})`,
              }}
              activeDot={{ r: 5 }}
            />
          ))}
        </LineChart>
      </ChartContainer>
      {curve.skipped.length > 0 && (
        <p className="text-xs text-muted-foreground">
          Not shown (no parameter count in models.yaml): {curve.skipped.join(", ")}
        </p>
      )}
    </div>
  )
}
