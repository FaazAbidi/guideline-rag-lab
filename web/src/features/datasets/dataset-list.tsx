"use client"

import { EmptyState } from "@/components/empty-state"
import { HorizontalBars } from "@/components/charts/horizontal-bars"
import { Section } from "@/components/section"
import { StatCard } from "@/components/stat-card"
import { ErrorMessage, Loading } from "@/components/status"
import { Badge } from "@/components/ui/badge"
import { useResource } from "@/hooks/use-resource"
import { useApi } from "@/lib/api/context"
import { breakdown, count, percent } from "@/lib/format"

function DatasetSummaryView({ name }: { name: string }) {
  const api = useApi()
  const summary = useResource(() => api.datasetSummary(name), name)

  if (summary.error) return <ErrorMessage error={summary.error} />
  if (!summary.data) return <Loading />
  const { dataset, splits, distributions, evidence } = summary.data
  const mapped = evidence[0]

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-3">
        <h2 className="text-lg font-semibold">{dataset.name}</h2>
        <Badge variant="outline">{dataset.trainable ? "trainable" : "evaluation only"}</Badge>
      </div>
      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard label="Items" value={count(dataset.item_count)} hint={dataset.source_format} />
        <StatCard
          label="Split"
          value={splits ? count(splits.test) : "—"}
          hint={splits ? breakdown(splits, ["dev", "test"]) : "not split yet"}
        />
        <StatCard
          label="Gold evidence found"
          value={mapped ? percent(mapped.match_rate) : "—"}
          hint={
            mapped
              ? `${mapped.matched} of ${mapped.matched + mapped.unmatched} excerpts in ${mapped.corpus}`
              : "not mapped yet"
          }
        />
      </div>
      <div className="grid gap-6 lg:grid-cols-2">
        {Object.entries(distributions).map(([field, counts]) => (
          <Section key={field} title={field}>
            <HorizontalBars counts={counts} label="Items" />
          </Section>
        ))}
      </div>
    </div>
  )
}

export function DatasetList() {
  const api = useApi()
  const datasets = useResource(() => api.datasets(), "datasets")

  if (datasets.error) return <ErrorMessage error={datasets.error} />
  if (!datasets.data) return <Loading />
  if (datasets.data.length === 0) {
    return <EmptyState title="No benchmark imported yet" command="grl dataset import" />
  }
  return (
    <div className="space-y-12">
      {datasets.data.map((dataset) => (
        <DatasetSummaryView key={dataset.name} name={dataset.name} />
      ))}
    </div>
  )
}
