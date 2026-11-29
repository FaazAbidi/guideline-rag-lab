import { Suspense } from "react"

import { Loading } from "@/components/status"
import { RunPage } from "@/features/runs/run-page"

export default function RunDetailPage() {
  return (
    <Suspense fallback={<Loading />}>
      <RunPage />
    </Suspense>
  )
}
