import type { AskRequest } from "@/lib/api/types"

export type AskDraft = {
  model: string
  question: string
  dataset: string
  item: string
  format: string
  index: string
  topK: number
  mitigations: string[]
}

export function toAskRequest(draft: AskDraft): AskRequest {
  const source = draft.item
    ? { dataset: draft.dataset, item: draft.item, format: draft.format }
    : { question: draft.question }
  return {
    model: draft.model,
    ...source,
    ...(draft.index ? { index: draft.index } : {}),
    top_k: draft.topK,
    mitigations: draft.mitigations.map((name) => ({ name })),
  }
}
