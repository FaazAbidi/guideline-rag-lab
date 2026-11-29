import { PageHeader } from "@/components/page-header"
import { RunList } from "@/features/runs/run-list"

export default function RunsPage() {
  return (
    <>
      <PageHeader title="Runs" description="Experiment runs started from the CLI." />
      <RunList />
    </>
  )
}
