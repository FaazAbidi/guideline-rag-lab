import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import type { GroupSummary } from "@/lib/api/types"
import { interval, percent } from "@/lib/format"

const counts = ["wrong", "abstained", "invalid", "errors"] as const

export function ReportTable({ groups, by }: { groups: GroupSummary[]; by: string[] }) {
  return (
    <Table>
      <TableHeader>
        <TableRow>
          {by.map((field) => (
            <TableHead key={field}>{field}</TableHead>
          ))}
          <TableHead>n</TableHead>
          <TableHead>Accuracy</TableHead>
          <TableHead>95% CI</TableHead>
          {counts.map((count) => (
            <TableHead key={count}>{count}</TableHead>
          ))}
          <TableHead>Unjudged</TableHead>
          <TableHead>Unsupported</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {groups.map((group) => (
          <TableRow key={Object.values(group.group).join("/")}>
            {by.map((field) => (
              <TableCell key={field}>{group.group[field]}</TableCell>
            ))}
            <TableCell>{group.n}</TableCell>
            <TableCell className="font-medium">{group.n ? percent(group.accuracy) : "—"}</TableCell>
            <TableCell>{group.n ? interval(group.ci_low, group.ci_high) : "—"}</TableCell>
            {counts.map((count) => (
              <TableCell key={count}>{group[count]}</TableCell>
            ))}
            <TableCell>{group.unjudged}</TableCell>
            <TableCell>{group.unsupported_claims}</TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}
