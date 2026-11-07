import { AlertTriangle } from "lucide-react"

import type { Translation } from "@/lib/api/types"

function Warning({ children }: { children: React.ReactNode }) {
  return (
    <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
      <AlertTriangle className="size-3.5" />
      {children}
    </p>
  )
}

export function TraceText({ text, translation }: { text: string; translation?: Translation }) {
  return (
    <div className="space-y-2">
      <p className="text-sm whitespace-pre-wrap">{translation?.text ?? text}</p>
      {translation && !translation.numbers_ok && (
        <Warning>Numbers differ from the original — check the German text</Warning>
      )}
      {translation && !translation.translated && (
        <Warning>This may not have been translated — the output still looks German</Warning>
      )}
      {translation?.truncated && <Warning>Translation was cut off</Warning>}
    </div>
  )
}
