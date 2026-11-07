"use client"

import { useState } from "react"
import { Bar, BarChart, CartesianGrid, Cell, ReferenceLine, XAxis, YAxis } from "recharts"

import { NativeSelect } from "@/components/native-select"
import { ErrorMessage } from "@/components/status"
import {
  type ChartConfig,
  ChartContainer,
  ChartTooltip,
  ChartTooltipContent,
} from "@/components/ui/chart"
import { Label } from "@/components/ui/label"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { useResource } from "@/hooks/use-resource"
import { useApi } from "@/lib/api/context"
import type { Comparison, ModelInfo } from "@/lib/api/types"
import { percent, pValue, signedPoints } from "@/lib/format"

import { modelOrder, shortLabels } from "./chart-data"

const config = {
  difference: { label: "Difference (pp)", color: "var(--delta-positive)" },
} satisfies ChartConfig

function EffectChart({
  comparisons,
  models,
}: {
  comparisons: Comparison[]
  models: Record<string, ModelInfo>
}) {
  const order = modelOrder(
    comparisons.map((c) => c.group.model),
    models,
  )
  const labels = shortLabels(order)
  const data = order.map((model) => {
    const c = comparisons.find((item) => item.group.model === model)!
    return {
      model: `${labels[model]}${c.p_value < 0.05 ? " *" : ""}`,
      difference: Math.round(c.difference * 1000) / 10,
    }
  })
  return (
    <div className="space-y-2">
      <ChartContainer config={config} className="w-full" style={{ height: data.length * 28 + 48 }}>
        <BarChart data={data} layout="vertical">
          <CartesianGrid horizontal={false} />
          <XAxis type="number" tickLine={false} axisLine={false} unit=" pp" />
          <YAxis
            type="category"
            dataKey="model"
            tickLine={false}
            axisLine={false}
            width={170}
            interval={0}
          />
          <ReferenceLine x={0} stroke="var(--muted-foreground)" />
          <ChartTooltip content={<ChartTooltipContent />} />
          <Bar dataKey="difference" radius={4} isAnimationActive={false}>
            {data.map((row) => (
              <Cell
                key={row.model}
                fill={row.difference >= 0 ? "var(--delta-positive)" : "var(--delta-negative)"}
              />
            ))}
          </Bar>
        </BarChart>
      </ChartContainer>
      <p className="text-xs text-muted-foreground">
        Blue: compared condition better; red: worse. * p &lt; 0.05 (exact McNemar test).
      </p>
    </div>
  )
}

function Picker({
  id,
  label,
  value,
  conditions,
  onChange,
}: {
  id: string
  label: string
  value: string
  conditions: string[]
  onChange: (value: string) => void
}) {
  return (
    <div className="space-y-2">
      <Label htmlFor={id}>{label}</Label>
      <NativeSelect id={id} value={value} onChange={(event) => onChange(event.target.value)}>
        <option value="">choose a condition</option>
        {conditions.map((condition) => (
          <option key={condition}>{condition}</option>
        ))}
      </NativeSelect>
    </div>
  )
}

export function EffectPanel({
  runs,
  conditions,
  judge,
  models,
}: {
  runs: string[]
  conditions: string[]
  judge: string
  models: Record<string, ModelInfo>
}) {
  const api = useApi()
  const [a, setA] = useState("")
  const [b, setB] = useState("")
  const ready = Boolean(a && b && a !== b && runs.length)
  const result = useResource(
    () => (ready ? api.analysisCompare({ runs, a, b, by: "model", judge }) : Promise.resolve(null)),
    `${runs.join(",")}/${a}/${b}/${judge}`,
  )

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap gap-4">
        <Picker id="baseline" label="Baseline" value={a} conditions={conditions} onChange={setA} />
        <Picker
          id="compared"
          label="Compared with"
          value={b}
          conditions={conditions}
          onChange={setB}
        />
      </div>
      {result.error && <ErrorMessage error={result.error} />}
      {!ready && (
        <p className="text-sm text-muted-foreground">
          Choose two different conditions to compare them on the same items.
        </p>
      )}
      {ready && result.data && (
        <>
          <EffectChart comparisons={result.data.comparisons} models={models} />
          <Table aria-label="Paired comparison">
            <TableHeader>
              <TableRow>
                <TableHead>Model</TableHead>
                <TableHead className="text-right">Pairs</TableHead>
                <TableHead className="text-right">{a}</TableHead>
                <TableHead className="text-right">{b}</TableHead>
                <TableHead className="text-right">Difference</TableHead>
                <TableHead className="text-right">p (McNemar)</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {result.data.comparisons.map((c) => (
                <TableRow key={c.group.model}>
                  <TableCell className="font-medium">{c.group.model}</TableCell>
                  <TableCell className="text-right tabular-nums">{c.pairs}</TableCell>
                  <TableCell className="text-right tabular-nums">{percent(c.accuracy_a)}</TableCell>
                  <TableCell className="text-right tabular-nums">{percent(c.accuracy_b)}</TableCell>
                  <TableCell className="text-right font-medium tabular-nums">
                    {signedPoints(c.difference)}
                  </TableCell>
                  <TableCell className="text-right tabular-nums">{pValue(c.p_value)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </>
      )}
    </div>
  )
}
