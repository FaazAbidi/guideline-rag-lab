"use client"

import { useParams } from "next/navigation"

import { RunDetail } from "./run-detail"

export function RunPage() {
  const { runId } = useParams<{ runId: string }>()
  return <RunDetail runId={runId} />
}
