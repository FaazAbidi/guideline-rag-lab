import { Badge } from "@/components/ui/badge"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import type { ChunkRef, Stage, Trace, Translation } from "@/lib/api/types"
import { pages } from "@/lib/format"

import { TraceText } from "./trace-text"

function Chunks({ title, chunks }: { title: string; chunks: ChunkRef[] }) {
  if (chunks.length === 0) return null
  return (
    <section className="space-y-2">
      <h3 className="text-sm font-medium">{title}</h3>
      <ol className="space-y-1 text-sm">
        {chunks.map((chunk) => (
          <li key={chunk.chunk_id} className="flex gap-3">
            <span className="w-6 text-muted-foreground">{chunk.rank}</span>
            <span>
              {chunk.guideline_key}, p. {pages(chunk.page_start, chunk.page_end)}
            </span>
            <span className="text-muted-foreground">{chunk.score.toFixed(2)}</span>
          </li>
        ))}
      </ol>
    </section>
  )
}

function describeStage(stage: Stage) {
  if (stage.stage === "after_retrieval") {
    return `kept ${stage.kept.length}, removed ${stage.removed.length}`
  }
  return Object.entries(stage.details)
    .map(([key, value]) => `${key} ${Array.isArray(value) ? value.length : String(value)}`)
    .join(", ")
}

export function TraceView({
  trace,
  translations,
}: {
  trace: Trace
  translations?: Map<string, Translation>
}) {
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center gap-2">
        <Badge>{trace.outcome ?? trace.status}</Badge>
        <span className="text-sm text-muted-foreground">
          {trace.model} · {trace.condition} · item {trace.item_id}
        </span>
      </div>
      <div className="grid gap-6 md:grid-cols-2">
        <Chunks title="Retrieved" chunks={trace.retrieved} />
        <Chunks title="Context sent to the model" chunks={trace.context} />
      </div>
      {trace.stages.length > 0 && (
        <ul className="space-y-1 text-sm">
          {trace.stages.map((stage) => (
            <li key={`${stage.name}-${stage.stage}`}>
              {stage.name}: {describeStage(stage)}
            </li>
          ))}
        </ul>
      )}
      <div className="space-y-3">
        {trace.messages.map((message, index) => (
          <Card key={index}>
            <CardHeader>
              <CardTitle className="text-xs text-muted-foreground uppercase">
                {message.role}
              </CardTitle>
            </CardHeader>
            <CardContent>
              <TraceText text={message.content} translation={translations?.get(message.content)} />
            </CardContent>
          </Card>
        ))}
      </div>
      <Card>
        <CardHeader>
          <CardTitle className="text-xs text-muted-foreground uppercase">model</CardTitle>
        </CardHeader>
        <CardContent className="space-y-2">
          {trace.completion ? (
            <TraceText
              text={trace.completion.text}
              translation={translations?.get(trace.completion.text)}
            />
          ) : (
            <p className="text-sm whitespace-pre-wrap">{trace.error}</p>
          )}
          {trace.completion && (
            <p className="text-xs text-muted-foreground">
              {trace.completion.prompt_tokens} prompt tokens ·{" "}
              {trace.completion.latency_s.toFixed(1)} s
            </p>
          )}
        </CardContent>
      </Card>
    </div>
  )
}
