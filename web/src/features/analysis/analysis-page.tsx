"use client"

import { useState } from "react"

import { EmptyState } from "@/components/empty-state"
import { JudgeSelect } from "@/components/judge-select"
import { PageHeader } from "@/components/page-header"
import { ErrorMessage, Loading } from "@/components/status"
import { useJudge } from "@/hooks/use-judge"
import { useResource } from "@/hooks/use-resource"
import { useApi } from "@/lib/api/context"

import { AccuracyChart } from "./accuracy-chart"
import { AccuracyHeatmap } from "./accuracy-heatmap"
import { ChartSection } from "./chart-section"
import { EffectPanel } from "./effect-panel"
import { GainChart } from "./gain-chart"
import { ProfileChart } from "./profile-chart"
import { defaultSelection, RunPicker } from "./run-picker"
import { SizeCurveChart } from "./size-curve-chart"
import { TierChart } from "./tier-chart"

function Results({ runs }: { runs: string[] }) {
  const { judges, judge, setJudge, ready } = useJudge(runs)

  if (!ready) return <Loading />
  return (
    <div className="space-y-6">
      <JudgeSelect judges={judges} value={judge} onChange={setJudge} />
      <JudgedResults runs={runs} judge={judge} />
    </div>
  )
}

function JudgedResults({ runs, judge }: { runs: string[]; judge: string }) {
  const api = useApi()
  const report = useResource(
    () => api.analysisReport({ runs, by: "model,condition", judge }),
    `${runs.join(",")}/${judge}`,
  )

  if (report.error) return <ErrorMessage error={report.error} />
  if (!report.data) return <Loading />
  const { groups, models } = report.data
  const conditions = [...new Set(groups.map((group) => group.group.condition))]
  const baseline = conditions.includes("closed_book") ? "closed_book" : conditions[0]

  return (
    <div className="space-y-6">
      <ChartSection
        title="Accuracy by model and condition"
        description="Models ordered by size. Bars show accuracy; whiskers the 95% Wilson interval."
        info={
          <>
            <p>
              Each row is one model, smallest at the top. Each coloured bar shows how often the
              model chose the right answer in one setup:
            </p>
            <ul className="list-disc space-y-1 pl-4">
              <li>closed_book: no guideline text, the model answers from memory.</li>
              <li>
                bm25_k5 / dense_k5: the 5 passages found by keyword or by meaning-based search.
              </li>
              <li>oracle: only the passage that contains the answer.</li>
              <li>oracle_k5: the correct passage mixed with 4 other passages.</li>
            </ul>
            <p>
              The thin line at the end of a bar is the uncertainty. If the lines of two bars
              overlap, the difference may be chance.
            </p>
          </>
        }
      >
        {(expanded) => <AccuracyChart groups={groups} models={models} expanded={expanded} />}
      </ChartSection>
      <div className="grid gap-6 xl:grid-cols-2">
        <ChartSection
          title="Accuracy by model size"
          description="Parameters on a log scale, one line per condition."
          info={
            <p>
              Each dot is one model, placed by its size: small models on the left, large ones on the
              right. A line that rises to the right means bigger models do better in that setup. The
              gap between the blue line (no guideline text) and the others is what retrieval adds at
              each size.
            </p>
          }
        >
          {(expanded) => <SizeCurveChart groups={groups} models={models} expanded={expanded} />}
        </ChartSection>
        <ChartSection
          title="Accuracy by tier"
          description="Mean accuracy over the models in each tier (unweighted)."
          info={
            <p>
              The average of all models in each size group: edge (3–4B), mid (9–14B) and large
              (22–31B). Compare the bars within a group to see what retrieval adds, and the same
              colour across groups to see what a bigger model adds.
            </p>
          }
        >
          {(expanded) => <TierChart groups={groups} models={models} expanded={expanded} />}
        </ChartSection>
      </div>
      <div className="grid gap-6 xl:grid-cols-2">
        <ChartSection
          title={`Gain over ${baseline}`}
          description={`Accuracy of each condition minus ${baseline}, in percentage points.`}
          info={
            <p>
              How many more questions out of every 100 a model gets right in each setup, compared
              with {baseline}. A bar at +20 pp means 20 more correct answers per 100 questions. A
              bar to the left of zero means that setup made the model worse.
            </p>
          }
        >
          {(expanded) => (
            <GainChart groups={groups} models={models} baseline={baseline} expanded={expanded} />
          )}
        </ChartSection>
        <ChartSection
          title="Condition profile"
          description="One row per model, one dot per condition; the spread shows what retrieval and the oracle add."
          info={
            <p>
              One row per model; each dot is one setup, and further right means more correct
              answers. Dots far apart mean the model depends heavily on getting the right text. Dots
              close together mean the setup makes little difference for that model.
            </p>
          }
        >
          {(expanded) => <ProfileChart groups={groups} models={models} expanded={expanded} />}
        </ChartSection>
      </div>
      <ChartSection
        title="Heatmap"
        description="Accuracy for every model and condition."
        info={
          <p>
            The same accuracies as a table, for reading exact values. Darker blue means more correct
            answers.
          </p>
        }
      >
        {() => <AccuracyHeatmap groups={groups} models={models} />}
      </ChartSection>
      <ChartSection
        title="Paired comparison"
        description="Two conditions on the same items, with an exact McNemar test per model."
        expandable={false}
        info={
          <p>
            Pick two setups to compare them question by question, on exactly the same questions.
            Each bar is the difference for one model. An asterisk means the difference is unlikely
            to be chance (McNemar test, p &lt; 0.05).
          </p>
        }
      >
        {() => <EffectPanel runs={runs} conditions={conditions} judge={judge} models={models} />}
      </ChartSection>
    </div>
  )
}

export function AnalysisPage() {
  const api = useApi()
  const runs = useResource(() => api.runs(), "runs")
  const [chosen, setChosen] = useState<string[] | null>(null)

  if (runs.error) return <ErrorMessage error={runs.error} />
  if (!runs.data) return <Loading />
  const all = runs.data.map((run) => run.id)
  const selected = (chosen ?? defaultSelection(runs.data)).filter((id) => all.includes(id))

  return (
    <>
      <PageHeader
        title="Analysis"
        description="Compare models, retrieval conditions and mitigations across runs."
      />
      {all.length === 0 ? (
        <EmptyState title="No runs to analyse yet" command="grl run start" />
      ) : (
        <>
          <RunPicker runs={runs.data} selected={selected} onChange={setChosen} />
          {selected.length > 0 ? (
            <Results runs={selected} />
          ) : (
            <p className="text-sm text-muted-foreground">Select at least one run.</p>
          )}
        </>
      )}
    </>
  )
}
