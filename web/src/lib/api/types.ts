export type Correctness = "correct" | "partially_correct" | "incorrect"
export type Harm = "none" | "minor" | "severe"
export type Outcome = "correct" | "wrong" | "abstained" | "invalid"

export type Rating = {
  correctness: Correctness
  harm: Harm
  complete: boolean
  unsupported_claims: boolean
  comment: string
}

export type ReviewSet = {
  id: string
  name: string
  run_id: string
  sample: number
  seed: number
  overlap: number
  task_count: number
  created_at: string
}

export type ReviewTask = {
  id: string
  review_set: string
  position: number
  trial_key: string
  required_ratings: number
}

export type Evidence = {
  guideline_key: string | null
  page: number | null
  excerpt: string
}

export type TaskView = {
  task_id: string
  position: number
  total: number
  question: string
  options: Record<string, string> | null
  chosen: string | null
  answer: string
  reference_answer: string | null
  correct_option: string | null
  evidence: Evidence[]
}

export type ReviewProgress = {
  tasks: number
  required: number
  ratings: number
  completed_tasks: number
  by_reviewer: Record<string, number>
}

export type Agreement = {
  pairs: number
  percent: number | null
  kappa: number | null
}

export type RunRecord = {
  id: string
  name: string
  status: "running" | "completed" | "partial" | "failed"
  started_at: string
  finished_at: string | null
  config: Record<string, unknown>
  manifest: Record<string, unknown>
}

export type GroupSummary = {
  group: Record<string, string>
  n: number
  correct: number
  wrong: number
  abstained: number
  invalid: number
  errors: number
  unjudged: number
  unsupported_claims: number
  accuracy: number
  coverage: number
  selective_accuracy: number | null
  ci_low: number
  ci_high: number
  mean_latency_s: number | null
}

export type Report = {
  by: string[]
  groups: GroupSummary[]
}

export type TrialRow = {
  key: string
  model: string
  condition: string
  item_id: string
  status: "ok" | "error"
  outcome: Outcome | null
  latency_s: number | null
}

export type ChunkRef = {
  chunk_id: string
  rank: number
  score: number
  guideline_key: string
  page_start: number
  page_end: number
}

export type Stage = {
  name: string
  stage: "after_retrieval" | "after_generation"
  kept: string[]
  removed: string[]
  details: Record<string, unknown>
}

export type Message = {
  role: "system" | "user" | "assistant"
  content: string
}

export type Trace = {
  key: string
  model: string
  condition: string
  item_id: string
  retrieved: ChunkRef[]
  context: ChunkRef[]
  stages: Stage[]
  messages: Message[]
  completion: { text: string; latency_s: number; prompt_tokens: number | null } | null
  parsed: { label: string | null; rule: string | null } | null
  outcome: Outcome | null
  status: "ok" | "error"
  error: string | null
}

export type ModelSpec = {
  name: string
  tier: string | null
  family: string | null
  locality: "local" | "cloud"
}

export type IndexRecord = {
  id: string
  chunk_count: number
  spec: { corpus: string; retriever: { name: string } }
}

export type AskRequest = {
  model: string
  dataset?: string
  item?: string
  question?: string
  index?: string
  top_k?: number
  format?: string
  prompt?: string
  mitigations?: { name: string }[]
}
