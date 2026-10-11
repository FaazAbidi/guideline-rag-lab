import { PageHeader } from "@/components/page-header"
import { ReviewHome } from "@/features/review/review-home"

export default function ReviewPage() {
  return (
    <>
      <PageHeader
        title="Physician review"
        description="Answers are blinded: model and condition are hidden."
      />
      <ReviewHome />
    </>
  )
}
