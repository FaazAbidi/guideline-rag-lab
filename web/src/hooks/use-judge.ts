"use client"

import { useState } from "react"

import { useResource } from "@/hooks/use-resource"
import { useApi } from "@/lib/api/context"

export function useJudge(runs: string[]) {
  const api = useApi()
  const result = useResource(() => api.judges(runs), runs.join(","))
  const [chosen, setChosen] = useState<string>()
  const judges = result.data ?? []
  const judge =
    chosen !== undefined && (chosen === "" || judges.includes(chosen)) ? chosen : (judges[0] ?? "")
  return { judges, judge, setJudge: setChosen, ready: !result.loading }
}
