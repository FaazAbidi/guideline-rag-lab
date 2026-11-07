import { render, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { describe, expect, it, vi } from "vitest"

import { ApiProvider } from "@/lib/api/context"
import type { Translation } from "@/lib/api/types"
import { fakeApi, trace } from "@/test/fixtures"

import { TranslatableTrace } from "./translatable-trace"

function translation(text: string, overrides: Partial<Translation> = {}): Translation {
  return {
    text,
    model: "qwen3.5-4b-ollama",
    numbers_ok: true,
    translated: true,
    truncated: false,
    cached: false,
    ...overrides,
  }
}

function setup(translate = vi.fn()) {
  const api = fakeApi({ translate })
  render(
    <ApiProvider value={api}>
      <TranslatableTrace trace={trace} />
    </ApiProvider>,
  )
  return api
}

describe("TranslatableTrace", () => {
  it("shows the original German by default without translating", () => {
    const api = setup()
    expect(screen.getByText("Frage: Was ist häufig?")).toBeInTheDocument()
    expect(screen.getByRole("button", { name: "Deutsch" })).toHaveAttribute("aria-pressed", "true")
    expect(api.translate).not.toHaveBeenCalled()
  })

  it("translates every text block when English is chosen", async () => {
    const user = userEvent.setup()
    const english: Record<string, string> = {
      "Du bist ein medizinischer Assistent.": "You are a medical assistant.",
      "Frage: Was ist häufig?": "Question: What is common?",
      "Antwort: B": "Answer: B",
    }
    const translate = vi.fn((texts: string[]) =>
      Promise.resolve({ translations: texts.map((text) => translation(english[text])) }),
    )
    setup(translate)
    await user.click(screen.getByRole("button", { name: "English" }))
    expect(await screen.findByText("Question: What is common?")).toBeInTheDocument()
    expect(await screen.findByText("Answer: B")).toBeInTheDocument()
    expect(translate.mock.calls.map(([texts]) => texts)).toEqual([
      ["Du bist ein medizinischer Assistent."],
      ["Frage: Was ist häufig?"],
      ["Antwort: B"],
    ])
    expect(screen.getByText(/Machine translation by qwen3.5-4b-ollama/)).toBeInTheDocument()
    await user.click(screen.getByRole("button", { name: "Deutsch" }))
    expect(screen.getByText("Frage: Was ist häufig?")).toBeInTheDocument()
  })

  it("warns when numbers differ or a translation was cut off", async () => {
    const user = userEvent.setup()
    const flagged: Record<string, Translation> = {
      "Du bist ein medizinischer Assistent.": translation("You are a medical assistant."),
      "Frage: Was ist häufig?": translation("Question: common?", { numbers_ok: false }),
      "Antwort: B": translation("Antwort", { truncated: true, translated: false }),
    }
    setup(vi.fn((texts: string[]) => Promise.resolve({ translations: [flagged[texts[0]]] })))
    await user.click(screen.getByRole("button", { name: "English" }))
    expect(
      await screen.findByText("Numbers differ from the original — check the German text"),
    ).toBeInTheDocument()
    expect(await screen.findByText("Translation was cut off")).toBeInTheDocument()
    expect(
      screen.getByText("This may not have been translated — the output still looks German"),
    ).toBeInTheDocument()
  })

  it("explains translation errors, such as a missing translation model", async () => {
    const user = userEvent.setup()
    setup(vi.fn().mockRejectedValue(new Error("Set translation_model in grl.yaml")))
    await user.click(screen.getByRole("button", { name: "English" }))
    await waitFor(() =>
      expect(screen.getByText("Set translation_model in grl.yaml")).toBeInTheDocument(),
    )
    expect(screen.getByText("Frage: Was ist häufig?")).toBeInTheDocument()
  })
})

describe("TranslatableTrace progress", () => {
  it("shows how many blocks are translated so far", async () => {
    const user = userEvent.setup()
    let release: () => void = () => undefined
    const pending = new Promise<void>((resolve) => {
      release = resolve
    })
    const translate = vi.fn(async (texts: string[]) => {
      if (texts[0] !== "Du bist ein medizinischer Assistent.") await pending
      return { translations: [translation(`EN ${texts[0]}`)] }
    })
    setup(translate)
    await user.click(screen.getByRole("button", { name: "English" }))
    expect(await screen.findByText("Translating 2 of 3…")).toBeInTheDocument()
    release()
    expect(await screen.findByText("EN Antwort: B")).toBeInTheDocument()
  })
})
