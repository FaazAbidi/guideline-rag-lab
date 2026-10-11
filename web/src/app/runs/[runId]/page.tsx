import { Suspense } from "react"

import { PageHeader } from "@/components/page-header"
import { Loading } from "@/components/status"
import { RunPage } from "@/features/runs/run-page"

export default function RunDetailPage() {
  return (
    <>
      <PageHeader title="Run" description="Accuracy with 95% Wilson intervals, and every trial." />
      <Suspense fallback={<Loading />}>
        <RunPage />
      </Suspense>
    </>
  )
}
