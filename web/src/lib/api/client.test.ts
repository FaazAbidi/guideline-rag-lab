import { describe, expect, it, vi } from "vitest"

import { ApiError, createApi } from "./client"

function respond(body: unknown, status = 200) {
  return vi.fn().mockResolvedValue(
    new Response(JSON.stringify(body), {
      status,
      headers: { "Content-Type": "application/json" },
    }),
  )
}

describe("createApi", () => {
  it("requests JSON from the base URL with query parameters", async () => {
    const fetcher = respond({ by: ["model"], groups: [] })
    await createApi("http://grl", fetcher).report("run-1", {
      by: "model,condition",
      judge: "gemma",
    })
    expect(fetcher.mock.calls[0][0]).toBe(
      "http://grl/api/runs/run-1/report?by=model%2Ccondition&judge=gemma",
    )
  })

  it("omits empty query parameters", async () => {
    const fetcher = respond({ by: [], groups: [] })
    await createApi("", fetcher).report("r", { by: "model" })
    expect(fetcher.mock.calls[0][0]).toBe("/api/runs/r/report?by=model")
  })

  it("raises ApiError with the server's error code and message", async () => {
    const fetcher = respond({ error: { code: "not_found", message: "Unknown run 'x'" } }, 404)
    const error = await createApi("", fetcher)
      .run("x")
      .catch((e) => e)
    expect(error).toBeInstanceOf(ApiError)
    expect(error).toMatchObject({ status: 404, code: "not_found", message: "Unknown run 'x'" })
  })

  it("raises ApiError for validation errors without an error body", async () => {
    const fetcher = respond({ detail: [{ msg: "field required" }] }, 422)
    const error = await createApi("", fetcher)
      .ask({ model: "m" })
      .catch((e) => e)
    expect(error).toMatchObject({ status: 422, code: "invalid_input", message: "field required" })
  })

  it("posts playground requests as JSON", async () => {
    const fetcher = respond({})
    await createApi("", fetcher).ask({ model: "m", question: "?" })
    const [url, init] = fetcher.mock.calls[0]
    expect(url).toBe("/api/ask")
    expect(init.method).toBe("POST")
    expect(JSON.parse(init.body)).toEqual({ model: "m", question: "?" })
  })

  it("builds analysis queries across several runs", async () => {
    const fetcher = respond({ by: [], groups: [], models: {} })
    await createApi("", fetcher).analysisReport({ runs: ["r1", "r2"], by: "model,condition" })
    expect(fetcher.mock.calls[0][0]).toBe("/api/analysis/report?runs=r1%2Cr2&by=model%2Ccondition")
  })

  it("encodes guideline keys and page numbers", async () => {
    const fetcher = respond({ text: "" })
    await createApi("", fetcher).guidelinePage("awmf-053-023@2.2", 21)
    expect(fetcher.mock.calls[0][0]).toBe("/api/guidelines/awmf-053-023%402.2/pages/21")
  })
})
