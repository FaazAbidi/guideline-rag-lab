import { PageHeader } from "@/components/page-header"
import { ModelList } from "@/features/models/model-list"

export default function ModelsPage() {
  return (
    <>
      <PageHeader
        title="Models"
        description="Locally deployable models, grouped by deployment tier."
      />
      <ModelList />
    </>
  )
}
