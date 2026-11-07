import { PageHeader } from "@/components/page-header"
import { DatasetList } from "@/features/datasets/dataset-list"

export default function DatasetsPage() {
  return (
    <>
      <PageHeader title="Datasets" description="Benchmark questions, splits and gold evidence." />
      <DatasetList />
    </>
  )
}
