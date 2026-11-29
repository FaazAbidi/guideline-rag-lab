"use client"

import { useState } from "react"

import { ErrorMessage, Loading } from "@/components/status"
import { TranslatableTrace } from "@/features/trace/translatable-trace"
import { useResource } from "@/hooks/use-resource"
import { useApi } from "@/lib/api/context"
import type { Trace } from "@/lib/api/types"

import { AskForm } from "./ask-form"
import { type AskDraft, toAskRequest } from "./ask-request"

export function Playground() {
  const api = useApi()
  const catalog = useResource(
    async () => ({ models: await api.models(), indexes: await api.indexes() }),
    "catalog",
  )
  const [trace, setTrace] = useState<Trace | null>(null)
  const [error, setError] = useState<Error | null>(null)
  const [busy, setBusy] = useState(false)

  async function ask(draft: AskDraft) {
    setBusy(true)
    setError(null)
    try {
      setTrace(await api.ask(toAskRequest(draft)))
    } catch (failure) {
      setError(failure as Error)
    } finally {
      setBusy(false)
    }
  }

  if (catalog.error) return <ErrorMessage error={catalog.error} />
  if (!catalog.data) return <Loading />

  return (
    <div className="grid gap-8 lg:grid-cols-[1fr_1fr]">
      <AskForm
        models={catalog.data.models}
        indexes={catalog.data.indexes}
        busy={busy}
        onAsk={ask}
      />
      <div className="space-y-4">
        {error && <ErrorMessage error={error} />}
        {trace && <TranslatableTrace trace={trace} />}
      </div>
    </div>
  )
}
