"use client"

import { Section } from "@/components/section"
import { ErrorMessage, Loading } from "@/components/status"
import { Badge } from "@/components/ui/badge"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { useResource } from "@/hooks/use-resource"
import { useApi } from "@/lib/api/context"
import type { ModelSpec } from "@/lib/api/types"

const tierOrder = ["edge", "mid", "large"]

function tierRank(tier: string) {
  const rank = tierOrder.indexOf(tier)
  return rank === -1 ? tierOrder.length : rank
}

function ModelTable({ tier, models }: { tier: string; models: ModelSpec[] }) {
  return (
    <section className="space-y-2">
      <h3 className="text-sm font-semibold">{tier.charAt(0).toUpperCase() + tier.slice(1)}</h3>
      <Table aria-label={`${tier} models`}>
        <TableHeader>
          <TableRow>
            <TableHead>Name</TableHead>
            <TableHead>Family</TableHead>
            <TableHead className="text-right">Parameters</TableHead>
            <TableHead>Quantization</TableHead>
            <TableHead>Runtime</TableHead>
            <TableHead>Locality</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {models.map((model) => (
            <TableRow key={model.name}>
              <TableCell className="font-medium">{model.name}</TableCell>
              <TableCell className="text-muted-foreground">{model.family ?? "—"}</TableCell>
              <TableCell className="text-right tabular-nums">
                {model.params_b == null ? "—" : `${model.params_b}B`}
              </TableCell>
              <TableCell>{model.quantization ?? "—"}</TableCell>
              <TableCell>{model.runtime ?? "—"}</TableCell>
              <TableCell>
                <Badge variant={model.locality === "local" ? "secondary" : "outline"}>
                  {model.locality}
                </Badge>
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </section>
  )
}

export function ModelList() {
  const api = useApi()
  const models = useResource(() => api.models(), "models")

  if (models.error) return <ErrorMessage error={models.error} />
  if (!models.data) return <Loading />
  const byTier = new Map<string, ModelSpec[]>()
  for (const model of [...models.data].sort((a, b) => (a.params_b ?? 0) - (b.params_b ?? 0))) {
    const tier = model.tier ?? "other"
    byTier.set(tier, [...(byTier.get(tier) ?? []), model])
  }
  const tiers = [...byTier.keys()].sort((a, b) => tierRank(a) - tierRank(b))

  return (
    <Section
      title="Registered models"
      description={`${models.data.length} models from models.yaml`}
    >
      <div className="space-y-8">
        {tiers.map((tier) => (
          <ModelTable key={tier} tier={tier} models={byTier.get(tier) ?? []} />
        ))}
      </div>
    </Section>
  )
}
