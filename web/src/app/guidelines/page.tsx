import { PageHeader } from "@/components/page-header"
import { GuidelineList } from "@/features/guidelines/guideline-list"

export default function GuidelinesPage() {
  return (
    <>
      <PageHeader title="Guidelines" description="AWMF guidelines in the retrieval corpus." />
      <GuidelineList />
    </>
  )
}
