import Link from "next/link"

import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import type { TrialRow } from "@/lib/api/types"

export function TrialsTable({ trials }: { trials: TrialRow[] }) {
  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead>Trial</TableHead>
          <TableHead>Model</TableHead>
          <TableHead>Condition</TableHead>
          <TableHead>Item</TableHead>
          <TableHead>Outcome</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {trials.map((trial) => (
          <TableRow key={trial.key}>
            <TableCell>
              <Link
                className="font-mono underline-offset-4 hover:underline"
                href={`/trials/${trial.key}`}
              >
                {trial.key}
              </Link>
            </TableCell>
            <TableCell>{trial.model}</TableCell>
            <TableCell>{trial.condition}</TableCell>
            <TableCell>{trial.item_id}</TableCell>
            <TableCell>{trial.outcome ?? trial.status}</TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}
