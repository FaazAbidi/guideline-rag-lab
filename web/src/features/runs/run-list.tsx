"use client"

import Link from "next/link"

import { EmptyState } from "@/components/empty-state"
import { Section } from "@/components/section"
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
import { dateTime, duration } from "@/lib/format"

export function RunList() {
  const api = useApi()
  const runs = useResource(() => api.runs(), "runs")

  if (runs.error) return <ErrorMessage error={runs.error} />
  if (!runs.data) return <Loading />
  if (runs.data.length === 0) return <EmptyState title="No runs yet" command="grl run start" />

  return (
    <Section title="All runs" description={`${runs.data.length} runs, newest first`}>
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Run</TableHead>
            <TableHead>Experiment</TableHead>
            <TableHead>Status</TableHead>
            <TableHead>Started</TableHead>
            <TableHead className="text-right">Duration</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {[...runs.data].reverse().map((run) => (
            <TableRow key={run.id}>
              <TableCell>
                <Link className="font-mono text-xs hover:underline" href={`/runs/${run.id}`}>
                  {run.id}
                </Link>
              </TableCell>
              <TableCell>{run.name}</TableCell>
              <TableCell>
                <Badge variant={run.status === "completed" ? "secondary" : "outline"}>
                  {run.status}
                </Badge>
              </TableCell>
              <TableCell className="text-muted-foreground">{dateTime(run.started_at)}</TableCell>
              <TableCell className="text-right tabular-nums">
                {duration(run.started_at, run.finished_at)}
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </Section>
  )
}
