import { describe, expect, it } from "vitest"

import {
  breakdown,
  count,
  duration,
  interval,
  pages,
  percent,
  pValue,
  signedPoints,
} from "./format"

describe("format", () => {
  it("formats proportions, intervals and page ranges", () => {
    expect(percent(0.75)).toBe("75.0%")
    expect(interval(0.6861, 0.805)).toBe("68.6–80.5%")
    expect(pages(21, 22)).toBe("21–22")
    expect(pages(5, 5)).toBe("5")
  })
})

describe("count and breakdown", () => {
  it("groups thousands and lists counts in a preferred order", () => {
    expect(count(2600)).toBe("2,600")
    expect(breakdown({ large: 4, edge: 5, mid: 4 }, ["edge", "mid", "large"])).toBe(
      "5 edge · 4 mid · 4 large",
    )
  })
})

describe("durations, differences and p-values", () => {
  it("formats them for reports", () => {
    expect(duration("2026-10-20T10:00:00Z", "2026-10-20T10:05:00Z")).toBe("5 min")
    expect(duration("2026-10-20T10:00:00Z", "2026-10-20T13:00:00Z")).toBe("3.0 h")
    expect(duration("2026-10-20T10:00:00Z", null)).toBe("running")
    expect(signedPoints(0.25)).toBe("+25.0 pp")
    expect(signedPoints(-0.031)).toBe("-3.1 pp")
    expect(pValue(0.0001)).toBe("< 0.001")
    expect(pValue(0.0421)).toBe("0.042")
  })
})
