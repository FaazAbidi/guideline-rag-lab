"use client"

import { useParams } from "next/navigation"

import { ErrorMessage, Loading } from "@/components/status"
import { useResource } from "@/hooks/use-resource"
import { useApi } from "@/lib/api/context"

import { TraceView } from "./trace-view"

export function TracePage() {
  const api = useApi()
  const { key } = useParams<{ key: string }>()
  const trace = useResource(() => api.trace(key), key)

  if (trace.error) return <ErrorMessage error={trace.error} />
  if (!trace.data) return <Loading />
  return <TraceView trace={trace.data} />
}
