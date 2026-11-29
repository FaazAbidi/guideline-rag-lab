"use client"

import { useEffect, useState } from "react"

import { useApi } from "@/lib/api/context"
import type { Translation } from "@/lib/api/types"

type State = { key: string; done: Map<string, Translation>; error: Error | null }

export function useTraceTranslation(texts: string[], enabled: boolean) {
  const api = useApi()
  const key = texts.join("\u0000")
  const [state, setState] = useState<State>({ key: "", done: new Map(), error: null })

  useEffect(() => {
    if (!enabled) return
    let active = true
    const pending = key.split("\u0000").filter(Boolean)
    async function run() {
      const done = new Map<string, Translation>()
      for (const text of pending) {
        const { translations } = await api.translate([text])
        if (!active) return
        done.set(text, translations[0])
        setState({ key, done: new Map(done), error: null })
      }
    }
    run().catch((error: Error) => active && setState({ key, done: new Map(), error }))
    return () => {
      active = false
    }
  }, [api, key, enabled])

  const current =
    state.key === key ? state : { key, done: new Map<string, Translation>(), error: null }
  return {
    translations: current.done,
    error: current.error,
    total: texts.length,
    finished: current.done.size,
  }
}
