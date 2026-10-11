"use client"

import { useCallback, useEffect, useEffectEvent, useState } from "react"

type State<T> = { data?: T; error: Error | null; loading: boolean }

export function useResource<T>(load: () => Promise<T>, key: string) {
  const [state, setState] = useState<State<T>>({ error: null, loading: true })
  const [version, setVersion] = useState(0)
  const fetchData = useEffectEvent(load)

  useEffect(() => {
    let active = true
    fetchData().then(
      (data) => active && setState({ data, error: null, loading: false }),
      (error: Error) => active && setState({ error, loading: false }),
    )
    return () => {
      active = false
    }
  }, [key, version])

  const reload = useCallback(() => {
    setState((previous) => ({ ...previous, loading: true }))
    setVersion((value) => value + 1)
  }, [])

  return { ...state, reload }
}
