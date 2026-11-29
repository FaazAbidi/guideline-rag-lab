"use client"

import { ChevronLeft, ChevronRight } from "lucide-react"
import { useState } from "react"

import { ExternalLink } from "@/components/external-link"
import { PageHeader } from "@/components/page-header"
import { Section } from "@/components/section"
import { StatCard } from "@/components/stat-card"
import { ErrorMessage, Loading } from "@/components/status"
import { Button } from "@/components/ui/button"
import { useResource } from "@/hooks/use-resource"
import { useApi } from "@/lib/api/context"
import { count } from "@/lib/format"

function Field({ label, value }: { label: string; value: string | null }) {
  return (
    <div>
      <dt className="text-xs text-muted-foreground">{label}</dt>
      <dd className="text-sm">{value ?? "—"}</dd>
    </div>
  )
}

export function GuidelineDetail({ guidelineKey }: { guidelineKey: string }) {
  const api = useApi()
  const [page, setPage] = useState(1)
  const summary = useResource(() => api.guideline(guidelineKey), guidelineKey)
  const text = useResource(() => api.guidelinePage(guidelineKey, page), `${guidelineKey}/${page}`)

  if (summary.error) return <ErrorMessage error={summary.error} />
  if (!summary.data) return <Loading />
  const { guideline, stats } = summary.data
  const meta = guideline.meta

  return (
    <>
      <PageHeader title={meta.title ?? guidelineKey} description={guidelineKey} />
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="Pages"
          value={stats.pages}
          hint={`${stats.empty_pages.length} without text`}
        />
        <StatCard label="Tables" value={stats.tables} />
        <StatCard label="Headings" value={stats.headings} />
        <StatCard label="Characters" value={count(stats.characters)} />
      </div>
      <div className="grid gap-6 lg:grid-cols-[1fr_2fr]">
        <Section title="Metadata">
          <dl className="grid gap-4">
            <Field label="Register number" value={meta.register_no} />
            <Field label="Version" value={meta.version} />
            <Field label="Published" value={meta.published} />
            <Field label="Specialty" value={meta.specialty} />
            <Field label="Source file" value={guideline.source_name} />
            <Field
              label="Extractor"
              value={`${guideline.extractor.name} ${guideline.extractor.version}`}
            />
            <Field label="SHA-256" value={guideline.sha256.slice(0, 16)} />
          </dl>
          {(meta.homepage_url || meta.source_url) && (
            <div className="mt-6 flex gap-4 border-t pt-4 text-sm">
              {meta.homepage_url && (
                <ExternalLink href={meta.homepage_url}>Guideline page</ExternalLink>
              )}
              {meta.source_url && <ExternalLink href={meta.source_url}>PDF</ExternalLink>}
            </div>
          )}
        </Section>
        <Section title="Extracted text" description={`Page ${page} of ${stats.pages}`}>
          <div className="mb-4 flex gap-2">
            <Button
              variant="outline"
              size="sm"
              aria-label="Previous page"
              disabled={page <= 1}
              onClick={() => setPage(page - 1)}
            >
              <ChevronLeft />
            </Button>
            <Button
              variant="outline"
              size="sm"
              aria-label="Next page"
              disabled={page >= stats.pages}
              onClick={() => setPage(page + 1)}
            >
              <ChevronRight />
            </Button>
          </div>
          {text.error && <ErrorMessage error={text.error} />}
          <pre className="max-h-[32rem] overflow-auto rounded-lg bg-muted/40 p-4 text-xs leading-relaxed whitespace-pre-wrap">
            {text.data?.text || (text.loading ? "Loading…" : "No text on this page.")}
          </pre>
        </Section>
      </div>
    </>
  )
}
