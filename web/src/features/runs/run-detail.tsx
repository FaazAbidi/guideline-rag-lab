"use client"

import { useState } from "react"

import { JudgeSelect } from "@/components/judge-select"
import { NativeSelect } from "@/components/native-select"
import { PageHeader } from "@/components/page-header"
import { Section } from "@/components/section"
import { StatCard } from "@/components/stat-card"
import { ErrorMessage, Loading } from "@/components/status"
import { Badge } from "@/components/ui/badge"
import { Progress } from "@/components/ui/progress"
import { AccuracyChart } from "@/features/analysis/accuracy-chart"
import { useJudge } from "@/hooks/use-judge"
import { useResource } from "@/hooks/use-resource"
import { useApi } from "@/lib/api/context"
import { count, duration } from "@/lib/format"

import { ReportTable } from "./report-table"
import { TrialsTable } from "./trials-table"

const outcomes = ["", "correct", "wrong", "abstained", "invalid"]

function RunReport({ runId, judge }: { runId: string; judge: string }) {
  const api = useApi()
  const report = useResource(
    () => api.report(runId, { by: "model,condition", judge }),
    `${runId}/${judge}`,
  )

  if (report.error) return <ErrorMessage error={report.error} />
  if (!report.data) return <Loading />
  return (
    <>
      <Section title="Accuracy" description="Per model and condition, with 95% Wilson intervals.">
        <AccuracyChart groups={report.data.groups} />
      </Section>
      <Section title="Results table">
        <ReportTable groups={report.data.groups} by={report.data.by} />
      </Section>
    </>
  )
}

function RunTrials({ runId, judge }: { runId: string; judge: string }) {
  const api = useApi()
  const [outcome, setOutcome] = useState("")
  const trials = useResource(
    () => api.trials(runId, { outcome, judge }),
    `${runId}/${outcome}/${judge}`,
  )

  return (
    <Section title="Trials" description="Open any trial to see its retrieval, prompt and answer.">
      <div className="mb-4 flex items-center gap-3">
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
    </Section>
  )
}

export function RunDetail({ runId }: { runId: string }) {
  const api = useApi()
  const summary = useResource(() => api.runSummary(runId), runId)
  const { judges, judge, setJudge, ready } = useJudge([runId])

  if (summary.error) return <ErrorMessage error={summary.error} />
  if (!summary.data) return <Loading />
  const { run, progress, models, conditions } = summary.data
  const done = progress.ok + progress.failed

  return (
    <>
      <PageHeader title={run.name} description={run.id}>
        <div className="flex items-center gap-3">
          <JudgeSelect judges={judges} value={judge} onChange={setJudge} />
          <Badge variant={run.status === "completed" ? "secondary" : "outline"}>{run.status}</Badge>
        </div>
      </PageHeader>
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="Progress"
          value={`${Math.round((done / Math.max(progress.planned, 1)) * 100)}%`}
          hint={
            <div className="space-y-2">
              <Progress value={(done / Math.max(progress.planned, 1)) * 100} />
              <p>{`${count(progress.ok)} of ${count(progress.planned)} trials done`}</p>
              <p>{`${progress.failed} failed · ${progress.pending} pending`}</p>
            </div>
          }
        />
        <StatCard label="Models" value={models.length} hint={models.join(", ")} />
        <StatCard label="Conditions" value={conditions.length} hint={conditions.join(", ")} />
        <StatCard label="Duration" value={duration(run.started_at, run.finished_at)} />
      </div>
      {ready ? (
        <>
          <RunReport runId={runId} judge={judge} />
          <RunTrials runId={runId} judge={judge} />
        </>
      ) : (
        <Loading />
      )}
    </>
  )
}
