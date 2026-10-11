import { Suspense } from "react"

import { PageHeader } from "@/components/page-header"
import { Loading } from "@/components/status"
import { TracePage } from "@/features/trace/trace-page"

export default function TrialPage() {
  return (
    <>
      <PageHeader title="Trial" description="Every stage of one answer." />
      <Suspense fallback={<Loading />}>
        <TracePage />
      </Suspense>
    </>
  )
}
