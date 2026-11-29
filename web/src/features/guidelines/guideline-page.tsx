"use client"

import { useParams } from "next/navigation"

import { GuidelineDetail } from "./guideline-detail"

export function GuidelinePage() {
  const { key } = useParams<{ key: string }>()
  return <GuidelineDetail guidelineKey={decodeURIComponent(key)} />
}
