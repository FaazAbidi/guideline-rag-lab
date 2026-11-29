"use client"

import { Bar, BarChart, CartesianGrid, XAxis, YAxis } from "recharts"

import {
  type ChartConfig,
  ChartContainer,
  ChartTooltip,
  ChartTooltipContent,
} from "@/components/ui/chart"

const config = { value: { label: "Count", color: "var(--chart-1)" } } satisfies ChartConfig

export function HorizontalBars({
  counts,
  label = "Count",
}: {
  counts: Record<string, number>
  label?: string
}) {
  const data = Object.entries(counts).map(([name, value]) => ({ name, value }))
  return (
    <ChartContainer
      config={{ value: { ...config.value, label } }}
      className="w-full"
      style={{ height: Math.max(120, data.length * 32) }}
    >
      <BarChart data={data} layout="vertical" margin={{ left: 8, right: 16 }}>
        <CartesianGrid horizontal={false} />
        <XAxis type="number" tickLine={false} axisLine={false} />
        <YAxis type="category" dataKey="name" tickLine={false} axisLine={false} width={150} />
        <ChartTooltip content={<ChartTooltipContent />} />
        <Bar
          dataKey="value"
          fill="var(--color-value)"
          radius={3}
          maxBarSize={24}
          isAnimationActive={false}
        />
      </BarChart>
    </ChartContainer>
  )
}
