import { PageHeader } from "@/components/page-header"
import { IndexList } from "@/features/indexes/index-list"

export default function IndexesPage() {
  return (
    <>
      <PageHeader title="Indexes" description="Chunked corpora and their retrieval method." />
      <IndexList />
    </>
  )
}
