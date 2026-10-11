import Link from "next/link"

import { PageHeader } from "@/components/page-header"
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"

const sections = [
  { href: "/review", title: "Review", text: "Rate model answers in a blinded review set." },
  { href: "/runs", title: "Runs", text: "Reports, trials and traces of experiment runs." },
  {
    href: "/playground",
    title: "Playground",
    text: "Ask a model with any retrieval and mitigation setting.",
  },
]

export default function Home() {
  return (
    <>
      <PageHeader
        title="Guideline RAG Lab"
        description="Language models on clinical practice guidelines."
      />
      <div className="grid gap-4 md:grid-cols-3">
        {sections.map((section) => (
          <Link key={section.href} href={section.href}>
            <Card className="h-full transition-colors hover:bg-muted/50">
              <CardHeader>
                <CardTitle>{section.title}</CardTitle>
                <CardDescription>{section.text}</CardDescription>
              </CardHeader>
            </Card>
          </Link>
        ))}
      </div>
    </>
  )
}
