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
    const api = createApi("http://grl", fetcher)
    await api.report("run-1", { by: "model,condition", judge: "gemma" })
    const [url] = fetcher.mock.calls[0]
    expect(url).toBe("http://grl/api/runs/run-1/report?by=model%2Ccondition&judge=gemma")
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

  it("returns null when there is no next task", async () => {
    const fetcher = respond(null)
    expect(await createApi("", fetcher).nextTask("set", "Dr. Müller")).toBeNull()
    expect(fetcher.mock.calls[0][0]).toBe("/api/review-sets/set/next?reviewer=Dr.+M%C3%BCller")
  })

  it("sends ratings with PUT and an encoded reviewer", async () => {
    const fetcher = respond({ task_id: "t" })
    const rating = {
      correctness: "correct" as const,
      harm: "none" as const,
      complete: true,
      unsupported_claims: false,
      comment: "",
    }
    await createApi("", fetcher).rate("t-0001", "Dr. Müller", rating)
    const [url, init] = fetcher.mock.calls[0]
    expect(url).toBe("/api/review-tasks/t-0001/ratings/Dr.%20M%C3%BCller")
    expect(init.method).toBe("PUT")
    expect(JSON.parse(init.body)).toEqual(rating)
    expect(init.headers).toEqual({ "Content-Type": "application/json" })
  })
})
