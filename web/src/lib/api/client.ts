import type {
  AnalysisReport,
  AskRequest,
  ComparisonReport,
  Corpus,
  DatasetInfo,
  DatasetSummary,
  GuidelinePage,
  GuidelineSummary,
  IndexDetail,
  IndexRecord,
  ModelSpec,
  Overview,
  Report,
  RunRecord,
  RunSummary,
  Trace,
  Translation,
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
    overview: () => request<Overview>("/api/overview"),
    corpora: () => request<Corpus[]>("/api/corpora"),
    guidelines: () => request<GuidelineSummary[]>("/api/guidelines"),
    guideline: (key: string) => request<GuidelineSummary>(`/api/guidelines/${segment(key)}`),
    guidelinePage: (key: string, page: number) =>
      request<GuidelinePage>(`/api/guidelines/${segment(key)}/pages/${page}`),
    models: () => request<ModelSpec[]>("/api/models"),
    indexes: () => request<IndexRecord[]>("/api/indexes"),
    index: (id: string) => request<IndexDetail>(`/api/indexes/${segment(id)}`),
    datasets: () => request<DatasetInfo[]>("/api/datasets"),
    datasetSummary: (name: string) =>
      request<DatasetSummary>(`/api/datasets/${segment(name)}/summary`),
    runs: () => request<RunRecord[]>("/api/runs"),
    run: (id: string) => request<RunRecord>(`/api/runs/${segment(id)}`),
    runSummary: (id: string) => request<RunSummary>(`/api/runs/${segment(id)}/summary`),
    report: (id: string, query: { by: string; judge?: string }) =>
      request<Report>(withQuery(`/api/runs/${segment(id)}/report`, query)),
    trials: (id: string, query: Query = {}) =>
      request<TrialRow[]>(withQuery(`/api/runs/${segment(id)}/trials`, query)),
    trace: (key: string) => request<Trace>(`/api/trials/${segment(key)}`),
    judges: (runs: string[]) =>
      request<string[]>(withQuery("/api/judges", { runs: runs.join(",") })),
    analysisReport: (query: { runs: string[]; by: string; judge?: string }) =>
      request<AnalysisReport>(
        withQuery("/api/analysis/report", { ...query, runs: query.runs.join(",") }),
      ),
    analysisCompare: (query: {
      runs: string[]
      a: string
      b: string
      by: string
      judge?: string
    }) =>
      request<ComparisonReport>(
        withQuery("/api/analysis/compare", { ...query, runs: query.runs.join(",") }),
      ),
    ask: (body: AskRequest) => send<Trace>("POST", "/api/ask", body),
    translate: (texts: string[]) =>
      send<{ translations: Translation[] }>("POST", "/api/translate", { texts }),
  }
}

export type Api = ReturnType<typeof createApi>

export const api = createApi()
