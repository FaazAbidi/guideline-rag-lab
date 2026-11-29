"use client"

import Link from "next/link"

import { ExternalLink } from "@/components/external-link"
import { Section } from "@/components/section"
import { ErrorMessage, Loading } from "@/components/status"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { useResource } from "@/hooks/use-resource"
import { useApi } from "@/lib/api/context"
import { count } from "@/lib/format"

import { PagesChart } from "./pages-chart"

export function GuidelineList() {
  const api = useApi()
  const guidelines = useResource(() => api.guidelines(), "guidelines")

  if (guidelines.error) return <ErrorMessage error={guidelines.error} />
  if (!guidelines.data) return <Loading />
  const data = guidelines.data
  const totalPages = data.reduce((sum, g) => sum + g.stats.pages, 0)
  const totalTables = data.reduce((sum, g) => sum + g.stats.tables, 0)

  return (
    <div className="space-y-6">
      <Section
        title="Imported guidelines"
        description={`${data.length} guidelines · ${count(totalPages)} pages · ${count(totalTables)} tables`}
      >
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Guideline</TableHead>
              <TableHead>Register</TableHead>
              <TableHead>Version</TableHead>
              <TableHead>Specialty</TableHead>
              <TableHead className="text-right">Pages</TableHead>
              <TableHead className="text-right">Tables</TableHead>
              <TableHead className="text-right">Empty pages</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {data.map(({ key, guideline, stats }) => (
              <TableRow key={key}>
                <TableCell className="max-w-md whitespace-normal">
                  <div className="flex items-start gap-2">
                    <Link
                      href={`/guidelines/${encodeURIComponent(key)}`}
                      className="font-medium hover:underline"
                    >
                      {guideline.meta.title ?? key}
                    </Link>
                    {guideline.meta.homepage_url && (
                      <ExternalLink
                        href={guideline.meta.homepage_url}
                        aria-label={`Open ${guideline.meta.title ?? key} in the guideline register`}
                        className="mt-0.5 text-muted-foreground hover:text-foreground"
                      />
                    )}
                  </div>
                </TableCell>
                <TableCell className="font-mono text-xs">{guideline.meta.register_no}</TableCell>
                <TableCell>{guideline.meta.version}</TableCell>
                <TableCell className="text-muted-foreground">{guideline.meta.specialty}</TableCell>
                <TableCell className="text-right tabular-nums">{stats.pages}</TableCell>
                <TableCell className="text-right tabular-nums">{stats.tables}</TableCell>
                <TableCell className="text-right tabular-nums">
                  {stats.empty_pages.length}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </Section>
      <Section title="Pages and tables per guideline" description="Extracted with Docling.">
        <PagesChart guidelines={data} />
      </Section>
    </div>
  )
}
