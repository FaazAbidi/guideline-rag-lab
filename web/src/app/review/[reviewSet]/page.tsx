import { Suspense } from "react"

import { PageHeader } from "@/components/page-header"
import { Loading } from "@/components/status"
import { ReviewSession } from "@/features/review/review-session"

export default function ReviewSessionPage() {
  return (
    <>
      <PageHeader title="Review" description="Rate each answer against the guideline evidence." />
      <Suspense fallback={<Loading />}>
        <ReviewSession />
      </Suspense>
    </>
  )
}
