import { Badge } from "@/components/ui/badge"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import type { TaskView } from "@/lib/api/types"

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="space-y-2">
      <h3 className="text-sm font-medium text-muted-foreground">{title}</h3>
      {children}
    </section>
  )
}

export function TaskCard({ view }: { view: TaskView }) {
  return (
    <Card>
      <CardHeader>
        <CardDescription>
          Task {view.position} of {view.total}
        </CardDescription>
        <CardTitle className="text-lg leading-snug">{view.question}</CardTitle>
      </CardHeader>
      <CardContent className="space-y-6">
        {view.options && (
          <ul aria-label="Options" className="space-y-1">
            {Object.entries(view.options).map(([label, text]) => (
              <li
                key={label}
                data-chosen={label === view.chosen}
                data-correct={label === view.correct_option}
                className="flex items-center gap-2 rounded-md px-2 py-1 data-[chosen=true]:bg-amber-50 data-[correct=true]:font-medium"
              >
                <span className="w-5">{label})</span>
                <span>{text}</span>
                {label === view.chosen && <Badge variant="outline">model</Badge>}
                {label === view.correct_option && <Badge>key</Badge>}
              </li>
            ))}
          </ul>
        )}
        <Section title="Model answer">
          <p className="rounded-md bg-muted p-3 whitespace-pre-wrap">{view.answer}</p>
        </Section>
        {view.reference_answer && (
          <Section title="Reference answer">
            <p data-slot="reference">{view.reference_answer}</p>
          </Section>
        )}
        {view.evidence.length > 0 && (
          <Section title="Guideline evidence">
            {view.evidence.map((evidence) => (
              <blockquote key={evidence.excerpt} className="border-l-2 pl-3">
                <p>{evidence.excerpt}</p>
                <footer className="text-xs text-muted-foreground">
                  {evidence.guideline_key}, p. {evidence.page}
                </footer>
              </blockquote>
            ))}
          </Section>
        )}
      </CardContent>
    </Card>
  )
}
