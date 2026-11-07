"use client"

import { useState } from "react"

import { type Language, LanguageToggle } from "@/components/language-toggle"
import { ErrorMessage } from "@/components/status"
import type { Trace } from "@/lib/api/types"

import { TraceView } from "./trace-view"
import { useTraceTranslation } from "./use-trace-translation"

function traceTexts(trace: Trace) {
  return [...trace.messages.map((message) => message.content), trace.completion?.text ?? ""].filter(
    Boolean,
  )
}

export function TranslatableTrace({ trace }: { trace: Trace }) {
  const [language, setLanguage] = useState<Language>("de")
  const english = language === "en"
  const progress = useTraceTranslation(traceTexts(trace), english)
  const model = [...progress.translations.values()][0]?.model
  const translating = english && !progress.error && progress.finished < progress.total

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <LanguageToggle value={language} onChange={setLanguage} />
        {translating && (
          <span className="text-sm text-muted-foreground">
            Translating {progress.finished + 1} of {progress.total}…
          </span>
        )}
        {english && model && (
          <span className="text-xs text-muted-foreground">
            Machine translation by {model}, for reading only. The model saw the German text.
          </span>
        )}
      </div>
      {english && progress.error && <ErrorMessage error={progress.error} />}
      <TraceView trace={trace} translations={english ? progress.translations : undefined} />
    </div>
  )
}
