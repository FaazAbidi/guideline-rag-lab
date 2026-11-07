import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import type { GroupSummary, ModelInfo } from "@/lib/api/types"
import { percent } from "@/lib/format"

import { heatmap, modelOrder, orderSeries, shortLabels } from "./chart-data"

const RAMP = [
  "#cde2fb",
  "#b7d3f6",
  "#9ec5f4",
  "#86b6ef",
  "#6da7ec",
  "#5598e7",
  "#3987e5",
  "#2a78d6",
  "#256abf",
  "#1c5cab",
  "#184f95",
]

function shade(value: number) {
  const step = Math.min(RAMP.length - 1, Math.max(0, Math.round(value * (RAMP.length - 1))))
  return { backgroundColor: RAMP[step], color: step >= 6 ? "white" : "#0b0b0b" }
}

export function AccuracyHeatmap({
  groups,
  models,
}: {
  groups: GroupSummary[]
  models: Record<string, ModelInfo>
}) {
  const matrix = heatmap(groups, "model", "condition")
  const rows = modelOrder(matrix.rows, models)
  const columns = orderSeries(matrix.columns)
  const labels = shortLabels(rows)
  return (
    <Table aria-label="Accuracy heatmap">
      <TableHeader>
        <TableRow>
          <TableHead>Model</TableHead>
          {columns.map((column) => (
            <TableHead key={column} className="text-center">
              {column}
            </TableHead>
          ))}
        </TableRow>
      </TableHeader>
      <TableBody>
        {rows.map((row) => (
          <TableRow key={row}>
            <TableCell className="font-medium" title={row}>
              {labels[row]}
            </TableCell>
            {columns.map((column) => {
              const value = matrix.value(row, column)
              return (
                <TableCell
                  key={column}
                  className="text-center tabular-nums"
                  style={value === undefined ? undefined : shade(value)}
                >
                  {value === undefined ? "—" : percent(value)}
                </TableCell>
              )
            })}
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}
