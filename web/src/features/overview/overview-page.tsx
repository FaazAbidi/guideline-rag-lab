"use client"

import { CheckCircle2, Circle } from "lucide-react"
import Link from "next/link"

import { PageHeader } from "@/components/page-header"
import { Section } from "@/components/section"
import { StatCard } from "@/components/stat-card"
import { ErrorMessage, Loading } from "@/components/status"
import { Badge } from "@/components/ui/badge"
import { useResource } from "@/hooks/use-resource"
import { useApi } from "@/lib/api/context"
import type { ReadinessStep } from "@/lib/api/types"
import { breakdown, count, dateTime } from "@/lib/format"

const tiers = ["edge", "mid", "large"]

function Readiness({ steps }: { steps: ReadinessStep[] }) {
  const done = steps.filter((step) => step.done).length
  return (
    <Section title="Benchmark readiness" description={`${done} of ${steps.length} steps done`}>
      <ul aria-label="Benchmark readiness" className="space-y-3">
        {steps.map((step) => (
          <li key={step.key} data-done={step.done} className="flex items-start gap-3">
            {step.done ? (
              <CheckCircle2 className="mt-0.5 size-4" />
            ) : (
              <Circle className="mt-0.5 size-4 text-muted-foreground" />
            )}
            <div>
              <p
                className={
                  step.done ? "text-sm font-medium" : "text-sm font-medium text-muted-foreground"
                }
              >
                {step.label}
              </p>
              <p className="text-xs text-muted-foreground">{step.detail}</p>
            </div>
          </li>
        ))}
      </ul>
    </Section>
  )
}

export function OverviewPage() {
  const api = useApi()
  const overview = useResource(() => api.overview(), "overview")
  const runs = useResource(() => api.runs(), "runs")

  if (overview.error) return <ErrorMessage error={overview.error} />
  if (!overview.data) return <Loading />
  const data = overview.data
  const items = data.datasets.reduce((sum, dataset) => sum + dataset.items, 0)

  return (
    <>
      <PageHeader
        title="Overview"
        description="State of the benchmark, models and experiment runs."
      />
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
        <StatCard
          label="Guidelines"
          value={data.guidelines.count}
          hint={`${count(data.guidelines.pages)} pages`}
        />
        <StatCard
          label="Indexes"
          value={Object.values(data.indexes).reduce((a, b) => a + b, 0)}
          hint={breakdown(data.indexes) || "none built"}
        />
        <StatCard
          label="Models"
          value={data.models.count}
          hint={breakdown(data.models.by_tier, tiers)}
        />
        <StatCard
          label="Benchmark items"
          value={count(items)}
          hint={data.datasets.map((dataset) => dataset.name).join(", ") || "no dataset yet"}
        />
        <StatCard label="Runs" value={data.runs.count} hint={`${count(data.runs.trials)} trials`} />
      </div>
      <div className="grid gap-6 lg:grid-cols-[1fr_2fr]">
        <Readiness steps={data.readiness} />
        <Section title="Recent runs" description="Latest experiment runs in this workspace.">
          {runs.data?.length ? (
            <ul className="divide-y">
              {[...runs.data]
                .reverse()
                .slice(0, 6)
                .map((run) => (
                  <li key={run.id} className="flex items-center justify-between gap-4 py-3">
                    <div className="min-w-0">
                      <Link
                        href={`/runs/${run.id}`}
                        className="block truncate font-mono text-sm hover:underline"
                      >
                        {run.id}
                      </Link>
                      <p className="text-xs text-muted-foreground">{dateTime(run.started_at)}</p>
                    </div>
                    <Badge variant={run.status === "completed" ? "secondary" : "outline"}>
                      {run.status}
                    </Badge>
                  </li>
                ))}
            </ul>
          ) : (
            <p className="text-sm text-muted-foreground">No runs yet.</p>
          )}
        </Section>
      </div>
    </>
  )
}
