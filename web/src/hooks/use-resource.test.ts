import { act, renderHook, waitFor } from "@testing-library/react"
import { describe, expect, it, vi } from "vitest"

import { useResource } from "./use-resource"

describe("useResource", () => {
  it("loads data and exposes loading state", async () => {
    const load = vi.fn().mockResolvedValue(42)
    const { result } = renderHook(() => useResource(load, "answer"))
    expect(result.current.loading).toBe(true)
    await waitFor(() => expect(result.current.data).toBe(42))
    expect(result.current.loading).toBe(false)
    expect(result.current.error).toBeNull()
  })

  it("captures errors", async () => {
    const { result } = renderHook(() =>
      useResource(() => Promise.reject(new Error("boom")), "boom"),
    )
    await waitFor(() => expect(result.current.error?.message).toBe("boom"))
    expect(result.current.data).toBeUndefined()
  })

  it("reloads on demand", async () => {
    const load = vi.fn().mockResolvedValueOnce(1).mockResolvedValueOnce(2)
    const { result } = renderHook(() => useResource(load, "answer"))
    await waitFor(() => expect(result.current.data).toBe(1))
    act(() => result.current.reload())
    await waitFor(() => expect(result.current.data).toBe(2))
  })

  it("reloads when dependencies change", async () => {
    const load = vi.fn((id: string) => Promise.resolve(id.toUpperCase()))
    const { result, rerender } = renderHook(({ id }) => useResource(() => load(id), id), {
      initialProps: { id: "a" },
    })
    await waitFor(() => expect(result.current.data).toBe("A"))
    rerender({ id: "b" })
    await waitFor(() => expect(result.current.data).toBe("B"))
  })
})
