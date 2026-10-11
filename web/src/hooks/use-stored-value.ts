"use client"

import { useSyncExternalStore } from "react"

const listeners = new Set<() => void>()
const memory = new Map<string, string>()

function subscribe(listener: () => void) {
  listeners.add(listener)
  window.addEventListener("storage", listener)
  return () => {
    listeners.delete(listener)
    window.removeEventListener("storage", listener)
  }
}

function read(key: string) {
  try {
    return window.localStorage.getItem(key) ?? memory.get(key) ?? ""
  } catch {
    return memory.get(key) ?? ""
  }
}

function write(key: string, value: string) {
  memory.set(key, value)
  try {
    window.localStorage.setItem(key, value)
  } catch {}
  listeners.forEach((listener) => listener())
}

export function useStoredValue(key: string) {
  const value = useSyncExternalStore(
    subscribe,
    () => read(key),
    () => "",
  )
  return [value, (next: string) => write(key, next)] as const
}
