"use client"

import { useState } from "react"

import { NativeSelect } from "@/components/native-select"
import { ErrorMessage, Loading } from "@/components/status"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { useResource } from "@/hooks/use-resource"
import { useApi } from "@/lib/api/context"

import { ReportTable } from "./report-table"
import { TrialsTable } from "./trials-table"

const outcomes = ["", "correct", "wrong", "abstained", "invalid"]

export function RunDetail({ runId }: { runId: string }) {
  const api = useApi()
  const [draft, setDraft] = useState({ by: "model,condition", judge: "" })
  const [query, setQuery] = useState(draft)
  const [outcome, setOutcome] = useState("")
  const run = useResource(() => api.run(runId), runId)
  const report = useResource(() => api.report(runId, query), `${runId}/${query.by}/${query.judge}`)
  const trials = useResource(() => api.trials(runId, { outcome }), `${runId}/${outcome}`)

  if (run.error) return <ErrorMessage error={run.error} />

  return (
    <div className="space-y-8">
      <form
        className="flex flex-wrap items-end gap-4"
        onSubmit={(event) => {
          event.preventDefault()
          setQuery(draft)
        }}
      >
        <div className="space-y-2">
          <Label htmlFor="group-by">Group by</Label>
          <Input
            id="group-by"
            value={draft.by}
            onChange={(event) => setDraft({ ...draft, by: event.target.value })}
          />
        </div>
        <div className="space-y-2">
          <Label htmlFor="judge">Judge (open answers)</Label>
          <Input
            id="judge"
            value={draft.judge}
            onChange={(event) => setDraft({ ...draft, judge: event.target.value })}
          />
        </div>
        <Button type="submit">Update report</Button>
      </form>
      {report.error && <ErrorMessage error={report.error} />}
      {report.loading && <Loading />}
      {report.data && <ReportTable groups={report.data.groups} by={report.data.by} />}
      <section className="space-y-3">
        <div className="flex items-center gap-3">
          <h2 className="text-lg font-semibold">Trials</h2>
          <NativeSelect
            aria-label="Outcome"
            value={outcome}
            onChange={(event) => setOutcome(event.target.value)}
          >
            {outcomes.map((value) => (
              <option key={value} value={value}>
                {value || "all outcomes"}
              </option>
            ))}
          </NativeSelect>
        </div>
        {trials.error && <ErrorMessage error={trials.error} />}
        {trials.data && <TrialsTable trials={trials.data} />}
      </section>
    </div>
  )
}
