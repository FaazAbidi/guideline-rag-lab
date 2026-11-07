export type Outcome = "correct" | "wrong" | "abstained" | "invalid"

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
  model: string
  tier: string | null
  family: string | null
  params_b: number | null
  quantization: string | null
  runtime: string | null
  locality: "local" | "cloud"
  base_url: string
}

export type IndexRecord = {
  id: string
  chunk_count: number
  created_at: string
  guideline_keys: string[]
  spec: {
    corpus: string
    chunker: { size: number; overlap: number; tokenizer: string }
    retriever: { name: string; model?: string }
  }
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

export type ExtractionStats = {
  pages: number
  empty_pages: number[]
  elements: number
  headings: number
  tables: number
  characters: number
}

export type GuidelineSummary = {
  key: string
  guideline: {
    meta: {
      guideline_id: string
      version: string
      title: string | null
      register_no: string | null
      specialty: string | null
      published: string | null
      source_url: string | null
      homepage_url: string | null
    }
    sha256: string
    source_name: string
    extractor: { name: string; version: string }
    page_count: number
    element_count: number
  }
  stats: ExtractionStats
}

export type GuidelinePage = { key: string; page: number; pages: number; text: string }

export type Corpus = { name: string; members: string[] }

export type ReadinessStep = { key: string; label: string; done: boolean; detail: string }

export type Overview = {
  guidelines: { count: number; pages: number }
  corpora: { name: string; guidelines: number }[]
  indexes: Record<string, number>
  models: { count: number; by_tier: Record<string, number> }
  datasets: { name: string; items: number }[]
  runs: { count: number; trials: number; by_status: Record<string, number> }
  latest_run: RunRecord | null
  readiness: ReadinessStep[]
}

export type IndexDetail = { index: IndexRecord; chunks_per_guideline: Record<string, number> }

export type DatasetInfo = {
  name: string
  source_format: string
  trainable: boolean
  item_count: number
  created_at: string
}

export type DatasetSummary = {
  dataset: DatasetInfo
  splits: Record<string, number> | null
  distributions: Record<string, Record<string, number>>
  evidence: { corpus: string; matched: number; unmatched: number; match_rate: number }[]
}

export type RunProgress = { planned: number; ok: number; failed: number; pending: number }

export type RunSummary = {
  run: RunRecord
  progress: RunProgress
  models: string[]
  conditions: string[]
  outcomes: Record<string, number>
}

export type ModelInfo = { tier: string | null; family: string | null; params_b: number | null }

export type AnalysisReport = Report & { models: Record<string, ModelInfo> }

export type Comparison = {
  group: Record<string, string>
  pairs: number
  accuracy_a: number
  accuracy_b: number
  difference: number
  only_a: number
  only_b: number
  p_value: number
}

export type ComparisonReport = { a: string; b: string; by: string[]; comparisons: Comparison[] }

export type Translation = {
  text: string
  model: string
  numbers_ok: boolean
  translated: boolean
  truncated: boolean
  cached: boolean
}
