import { PageHeader } from "@/components/page-header"
import { Playground } from "@/features/playground/playground"

export default function PlaygroundPage() {
  return (
    <>
      <PageHeader title="Playground" description="Try a model with retrieval and mitigations." />
      <Playground />
    </>
  )
}
