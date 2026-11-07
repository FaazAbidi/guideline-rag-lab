import { vi } from "vitest"

import type { Api } from "@/lib/api/client"

export function fakeApi(overrides: Partial<Api> = {}): Api {
  const unexpected = (name: string) =>
    vi.fn(() => Promise.reject(new Error(`unexpected call to ${name}`)))
  const base = Object.fromEntries(
    [
      "overview",
      "corpora",
      "guidelines",
      "guideline",
      "guidelinePage",
      "models",
      "indexes",
      "index",
      "datasets",
      "datasetSummary",
      "runs",
      "run",
      "runSummary",
      "report",
      "trials",
      "trace",
      "judges",
      "analysisReport",
      "analysisCompare",
      "ask",
      "translate",
    ].map((name) => [name, unexpected(name)]),
  )
  return { ...base, ...overrides } as Api
}

export const run = {
  id: "20261020-pilot-abc",
  name: "pilot",
  status: "completed" as const,
  started_at: "2026-10-20T10:00:00Z",
  finished_at: "2026-10-20T10:05:00Z",
  config: {},
  manifest: {},
}

export const groupSummary = {
  group: { model: "qwen3.5-4b", condition: "bm25_k5" },
  n: 200,
  correct: 150,
  wrong: 40,
  abstained: 6,
  invalid: 4,
  errors: 0,
  unjudged: 0,
  unsupported_claims: 0,
  accuracy: 0.75,
  coverage: 0.97,
  selective_accuracy: 0.773,
  ci_low: 0.686,
  ci_high: 0.805,
  mean_latency_s: 2.4,
}

export const trialRow = {
  key: "trial-1",
  model: "qwen3.5-4b",
  condition: "bm25_k5",
  item_id: "17",
  status: "ok" as const,
  outcome: "wrong" as const,
  latency_s: 2.1,
}

export const trace = {
  key: "trial-1",
  model: "qwen3.5-4b",
  condition: "bm25_k5",
  item_id: "17",
  retrieved: [
    {
      chunk_id: "c1",
      rank: 1,
      score: 9.4,
      guideline_key: "awmf-053-023@2.2",
      page_start: 21,
      page_end: 22,
    },
  ],
  context: [
    {
      chunk_id: "c1",
      rank: 1,
      score: 0.9,
      guideline_key: "awmf-053-023@2.2",
      page_start: 21,
      page_end: 22,
    },
  ],
  stages: [
    {
      name: "rerank",
      stage: "after_retrieval" as const,
      kept: ["c1"],
      removed: ["c2"],
      details: {},
    },
  ],
  messages: [
    { role: "system" as const, content: "Du bist ein medizinischer Assistent." },
    { role: "user" as const, content: "Frage: Was ist häufig?" },
  ],
  completion: { text: "Antwort: B", latency_s: 2.1, prompt_tokens: 812 },
  parsed: { label: "B", rule: "strict" },
  outcome: "correct" as const,
  status: "ok" as const,
  error: null,
}

export const guidelineSummary = {
  key: "awmf-053-023@2.2",
  guideline: {
    meta: {
      guideline_id: "awmf-053-023",
      version: "2.2",
      title: "Brustschmerz",
      register_no: "053-023",
      specialty: "general_medicine",
      published: "2025-07",
      source_url: "https://register.awmf.org/assets/guidelines/053-023l.pdf",
      homepage_url: "https://register.awmf.org/de/leitlinien/detail/053-023",
    },
    sha256: "fa28aeeb",
    source_name: "053-023l.pdf",
    extractor: { name: "docling", version: "2.137.0" },
    page_count: 71,
    element_count: 900,
  },
  stats: {
    pages: 71,
    empty_pages: [],
    elements: 900,
    headings: 75,
    tables: 43,
    characters: 210012,
  },
}

export const overview = {
  guidelines: { count: 10, pages: 1743 },
  corpora: [{ name: "cpgqa-de-10", guidelines: 10 }],
  indexes: { bm25: 1, dense: 1 },
  models: { count: 13, by_tier: { edge: 5, large: 4, mid: 4 } },
  datasets: [{ name: "cpgqa-de", items: 200 }],
  runs: { count: 1, trials: 2600, by_status: { completed: 1 } },
  latest_run: run,
  readiness: [
    { key: "guidelines", label: "Guidelines imported", done: true, detail: "10 guidelines" },
    { key: "dataset", label: "Benchmark imported", done: false, detail: "none" },
  ],
}

export const runSummary = {
  run,
  progress: { planned: 100, ok: 90, failed: 4, pending: 6 },
  models: ["qwen3.5-4b", "gemma-4-31b"],
  conditions: ["closed_book", "bm25_k5"],
  outcomes: { correct: 70, wrong: 20 },
}

export const indexRecord = {
  id: "0f0c031b6ebcd2a5",
  chunk_count: 3142,
  created_at: "2026-10-11T15:49:43Z",
  guideline_keys: ["awmf-053-023@2.2"],
  spec: {
    corpus: "cpgqa-de-10",
    chunker: { size: 500, overlap: 50, tokenizer: "cl100k_base" },
    retriever: { name: "bm25" },
  },
}

export const modelSpecs = [
  {
    name: "qwen3.5-4b",
    model: "qwen3.5-4b-q4",
    tier: "edge",
    family: "qwen",
    params_b: 4.7,
    quantization: "Q4_K_M",
    runtime: "llama.cpp",
    locality: "local" as const,
    base_url: "http://127.0.0.1:8080/v1",
  },
  {
    name: "gemma-4-31b",
    model: "gemma-4-31b-q4",
    tier: "large",
    family: "gemma",
    params_b: 31.3,
    quantization: "Q4_K_M",
    runtime: "llama.cpp",
    locality: "local" as const,
    base_url: "http://127.0.0.1:8081/v1",
  },
]

export const datasetSummary = {
  dataset: {
    name: "cpgqa-de",
    source_format: "cpgqa-de",
    trainable: false,
    item_count: 200,
    created_at: "2026-10-20T10:00:00Z",
  },
  splits: { dev: 40, test: 160 },
  distributions: {
    question_type: { knowledge: 68, whats_next: 78 },
    guideline_key: { "awmf-053-023@2.2": 20 },
  },
  evidence: [{ corpus: "cpgqa-de-10", matched: 150, unmatched: 14, match_rate: 0.915 }],
}
