import type {
  Agreement,
  AskRequest,
  IndexRecord,
  ModelSpec,
  Rating,
  Report,
  ReviewProgress,
  ReviewSet,
  ReviewTask,
  RunRecord,
  TaskView,
  Trace,
  TrialRow,
} from "./types"

type Query = Record<string, string | undefined>
type Fetcher = typeof fetch

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
  ) {
    super(message)
  }
}

function withQuery(path: string, query: Query = {}) {
  const entries = Object.entries(query).filter((entry): entry is [string, string] =>
    Boolean(entry[1]),
  )
  return entries.length ? `${path}?${new URLSearchParams(entries)}` : path
}

async function failure(response: Response) {
  const body = await response.json().catch(() => null)
  if (body?.error) return new ApiError(response.status, body.error.code, body.error.message)
  const detail = Array.isArray(body?.detail) ? body.detail[0]?.msg : body?.detail
  const code = response.status === 422 ? "invalid_input" : "http_error"
  return new ApiError(response.status, code, detail ?? response.statusText)
}

export function createApi(baseUrl = "", fetcher: Fetcher = fetch) {
  async function request<T>(path: string, init?: RequestInit): Promise<T> {
    const response = await fetcher(`${baseUrl}${path}`, init)
    if (!response.ok) throw await failure(response)
    return response.json() as Promise<T>
  }

  function send<T>(method: string, path: string, body: unknown) {
    return request<T>(path, {
      method,
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    })
  }

  const segment = encodeURIComponent

  return {
    models: () => request<ModelSpec[]>("/api/models"),
    indexes: () => request<IndexRecord[]>("/api/indexes"),
    runs: () => request<RunRecord[]>("/api/runs"),
    run: (id: string) => request<RunRecord>(`/api/runs/${segment(id)}`),
    report: (id: string, query: { by: string; judge?: string }) =>
      request<Report>(withQuery(`/api/runs/${segment(id)}/report`, query)),
    trials: (id: string, query: Query = {}) =>
      request<TrialRow[]>(withQuery(`/api/runs/${segment(id)}/trials`, query)),
    trace: (key: string) => request<Trace>(`/api/trials/${segment(key)}`),
    ask: (body: AskRequest) => send<Trace>("POST", "/api/ask", body),
    reviewSets: () => request<ReviewSet[]>("/api/review-sets"),
    nextTask: (reviewSet: string, reviewer: string) =>
      request<ReviewTask | null>(
        withQuery(`/api/review-sets/${segment(reviewSet)}/next`, { reviewer }),
      ),
    taskView: (taskId: string) => request<TaskView>(`/api/review-tasks/${segment(taskId)}`),
    rate: (taskId: string, reviewer: string, rating: Rating) =>
      send("PUT", `/api/review-tasks/${segment(taskId)}/ratings/${segment(reviewer)}`, rating),
    progress: (reviewSet: string) =>
      request<ReviewProgress>(`/api/review-sets/${segment(reviewSet)}/progress`),
    agreement: (reviewSet: string) =>
      request<Agreement>(`/api/review-sets/${segment(reviewSet)}/agreement`),
  }
}

export type Api = ReturnType<typeof createApi>

export const api = createApi()
