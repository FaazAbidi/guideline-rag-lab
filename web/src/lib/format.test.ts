import { describe, expect, it } from "vitest"

import { interval, pages, percent } from "./format"

describe("format", () => {
  it("formats proportions, intervals and page ranges", () => {
    expect(percent(0.75)).toBe("75.0%")
    expect(interval(0.6861, 0.805)).toBe("68.6–80.5%")
    expect(pages(21, 22)).toBe("21–22")
    expect(pages(5, 5)).toBe("5")
  })
})
