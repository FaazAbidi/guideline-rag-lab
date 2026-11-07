import { Suspense } from "react"

import { Loading } from "@/components/status"
import { GuidelinePage } from "@/features/guidelines/guideline-page"

export default function GuidelineDetailPage() {
  return (
    <Suspense fallback={<Loading />}>
      <GuidelinePage />
    </Suspense>
  )
}
