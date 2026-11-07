"use client"

import { EmptyState } from "@/components/empty-state"
import { HorizontalBars } from "@/components/charts/horizontal-bars"
import { ErrorMessage, Loading } from "@/components/status"
import { Badge } from "@/components/ui/badge"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { useResource } from "@/hooks/use-resource"
import { useApi } from "@/lib/api/context"
import type { IndexRecord } from "@/lib/api/types"
import { count, dateTime } from "@/lib/format"

function IndexCard({ index }: { index: IndexRecord }) {
  const api = useApi()
  const detail = useResource(() => api.index(index.id), index.id)
  const { chunker, retriever } = index.spec
  return (
    <Card>
      <CardHeader>
        <div className="flex items-center gap-2">
          <CardTitle className="font-mono text-sm">{index.id}</CardTitle>
          <Badge>{retriever.name}</Badge>
          {retriever.model && <Badge variant="outline">{retriever.model}</Badge>}
        </div>
        <CardDescription>
          {chunker.size} tokens · {chunker.overlap} overlap · {chunker.tokenizer}
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="flex gap-6 text-sm text-muted-foreground">
          <span>{count(index.chunk_count)} chunks</span>
          <span>corpus {index.spec.corpus}</span>
          <span>{dateTime(index.created_at)}</span>
        </div>
        {detail.data && <HorizontalBars counts={detail.data.chunks_per_guideline} label="Chunks" />}
      </CardContent>
    </Card>
  )
}

export function IndexList() {
  const api = useApi()
  const indexes = useResource(() => api.indexes(), "indexes")

  if (indexes.error) return <ErrorMessage error={indexes.error} />
  if (!indexes.data) return <Loading />
  if (indexes.data.length === 0)
    return <EmptyState title="No indexes yet" command="grl index build" />
  return (
    <div className="grid gap-6 xl:grid-cols-2">
      {indexes.data.map((index) => (
        <IndexCard key={index.id} index={index} />
      ))}
    </div>
  )
}
