"use client"

import { useState } from "react"

import { NativeSelect } from "@/components/native-select"
import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Textarea } from "@/components/ui/textarea"
import type { IndexRecord, ModelSpec } from "@/lib/api/types"

import type { AskDraft } from "./ask-request"

const mitigationNames = ["rerank", "nli_filter", "citation", "compression"]
const formats = ["mcq4", "mcq5", "mcq6", "open"]

type Props = {
  models: ModelSpec[]
  indexes: IndexRecord[]
  busy: boolean
  onAsk: (draft: AskDraft) => void
}

export function AskForm({ models, indexes, busy, onAsk }: Props) {
  const [draft, setDraft] = useState<AskDraft>({
    model: models[0]?.name ?? "",
    question: "",
    dataset: "",
    item: "",
    format: "mcq4",
    index: "",
    topK: 5,
    mitigations: [],
  })
  const update = (changes: Partial<AskDraft>) => setDraft({ ...draft, ...changes })
  const toggle = (name: string, on: boolean) =>
    update({
      mitigations: on
        ? [...draft.mitigations, name]
        : draft.mitigations.filter((other) => other !== name),
    })
  const ready = Boolean(draft.model && (draft.question.trim() || (draft.dataset && draft.item)))

  return (
    <form
      className="space-y-4"
      onSubmit={(event) => {
        event.preventDefault()
        onAsk(draft)
      }}
    >
      <div className="grid gap-4 sm:grid-cols-3">
        <div className="space-y-2">
          <Label htmlFor="model">Model</Label>
          <NativeSelect
            id="model"
            value={draft.model}
            onChange={(e) => update({ model: e.target.value })}
          >
            {models.map((model) => (
              <option key={model.name}>{model.name}</option>
            ))}
          </NativeSelect>
        </div>
        <div className="space-y-2">
          <Label htmlFor="index">Index</Label>
          <NativeSelect
            id="index"
            value={draft.index}
            onChange={(e) => update({ index: e.target.value })}
          >
            <option value="">none (closed book)</option>
            {indexes.map((index) => (
              <option key={index.id} value={index.id}>
                {index.id}
              </option>
            ))}
          </NativeSelect>
        </div>
        <div className="space-y-2">
          <Label htmlFor="top-k">Top k</Label>
          <Input
            id="top-k"
            type="number"
            min={1}
            value={draft.topK}
            onChange={(e) => update({ topK: Number(e.target.value) })}
          />
        </div>
      </div>
      <div className="space-y-2">
        <Label htmlFor="question">Question</Label>
        <Textarea
          id="question"
          value={draft.question}
          onChange={(e) => update({ question: e.target.value })}
          placeholder="Free question (answered in open format)"
        />
      </div>
      <div className="grid gap-4 sm:grid-cols-3">
        <div className="space-y-2">
          <Label htmlFor="dataset">Dataset</Label>
          <Input
            id="dataset"
            value={draft.dataset}
            onChange={(e) => update({ dataset: e.target.value })}
          />
        </div>
        <div className="space-y-2">
          <Label htmlFor="item">Item id</Label>
          <Input id="item" value={draft.item} onChange={(e) => update({ item: e.target.value })} />
        </div>
        <div className="space-y-2">
          <Label htmlFor="format">Answer format</Label>
          <NativeSelect
            id="format"
            value={draft.format}
            onChange={(e) => update({ format: e.target.value })}
          >
            {formats.map((format) => (
              <option key={format}>{format}</option>
            ))}
          </NativeSelect>
        </div>
      </div>
      <fieldset className="flex flex-wrap gap-4">
        <legend className="mb-2 text-sm font-medium">Mitigations</legend>
        {mitigationNames.map((name) => (
          <Label key={name} className="font-normal">
            <Checkbox
              aria-label={name}
              checked={draft.mitigations.includes(name)}
              onCheckedChange={(checked) => toggle(name, checked)}
            />
            {name}
          </Label>
        ))}
      </fieldset>
      <Button type="submit" disabled={!ready || busy}>
        {busy ? "Asking…" : "Ask"}
      </Button>
    </form>
  )
}
