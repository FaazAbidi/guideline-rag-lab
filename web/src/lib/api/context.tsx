"use client"

import { createContext, type ReactNode, useContext } from "react"

import { type Api, api } from "./client"

const ApiContext = createContext<Api>(api)

export function ApiProvider({ value, children }: { value: Api; children: ReactNode }) {
  return <ApiContext.Provider value={value}>{children}</ApiContext.Provider>
}

export function useApi() {
  return useContext(ApiContext)
}
