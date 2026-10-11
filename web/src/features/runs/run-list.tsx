"use client"

import Link from "next/link"

import { ErrorMessage, Loading } from "@/components/status"
import { Badge } from "@/components/ui/badge"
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

export function RunList() {
  const api = useApi()
  const runs = useResource(() => api.runs(), "runs")

  if (runs.error) return <ErrorMessage error={runs.error} />
  if (runs.loading) return <Loading />

  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead>Run</TableHead>
          <TableHead>Experiment</TableHead>
          <TableHead>Status</TableHead>
          <TableHead>Started</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {runs.data?.map((run) => (
          <TableRow key={run.id}>
            <TableCell>
              <Link className="underline-offset-4 hover:underline" href={`/runs/${run.id}`}>
                {run.id}
              </Link>
            </TableCell>
            <TableCell>{run.name}</TableCell>
            <TableCell>
              <Badge variant={run.status === "completed" ? "secondary" : "destructive"}>
                {run.status}
              </Badge>
            </TableCell>
            <TableCell>{new Date(run.started_at).toLocaleString()}</TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}
