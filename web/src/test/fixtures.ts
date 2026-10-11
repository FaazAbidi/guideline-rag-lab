import { vi } from "vitest"

import type { Api } from "@/lib/api/client"
import type { ReviewProgress, ReviewTask, TaskView } from "@/lib/api/types"

export const task: ReviewTask = {
  id: "pilot-0001",
  review_set: "pilot",
  position: 1,
  trial_key: "abc",
  required_ratings: 1,
}

export const mcqView: TaskView = {
  task_id: "pilot-0001",
  position: 1,
  total: 2,
  question: "Wie lange soll die adjuvante Chemotherapie dauern?",
  options: { A: "3 Monate", B: "6 Monate", C: "12 Monate" },
  chosen: "A",
  answer: "Antwort: A",
  reference_answer: "6 Monate",
  correct_option: "B",
  evidence: [{ guideline_key: "awmf-032-010ol@3.1", page: 88, excerpt: "sechs Monate" }],
}

export const progress: ReviewProgress = {
  tasks: 2,
  required: 2,
  ratings: 1,
  completed_tasks: 1,
  by_reviewer: { anna: 1 },
}

export function fakeApi(overrides: Partial<Api> = {}): Api {
  const unexpected = (name: string) =>
    vi.fn(() => Promise.reject(new Error(`unexpected call to ${name}`)))
  const base = Object.fromEntries(
    [
      "models",
      "indexes",
      "runs",
      "run",
      "report",
      "trials",
      "trace",
      "ask",
      "reviewSets",
      "nextTask",
      "taskView",
      "rate",
      "progress",
      "agreement",
    ].map((name) => [name, unexpected(name)]),
  )
  return { ...base, ...overrides } as Api
}

export const reviewSet = {
  id: "pilot",
  name: "Pilot",
  run_id: "20261020-pilot-abc",
  sample: 2,
  seed: 1,
  overlap: 0.5,
  task_count: 2,
  created_at: "2026-10-20T10:00:00Z",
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
