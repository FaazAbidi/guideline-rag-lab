"use client"

import Link from "next/link"

import { ErrorMessage, Loading } from "@/components/status"
import { buttonVariants } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { useResource } from "@/hooks/use-resource"
import { useStoredValue } from "@/hooks/use-stored-value"
import { useApi } from "@/lib/api/context"

export function ReviewHome() {
  const api = useApi()
  const [reviewer, setReviewer] = useStoredValue("grl.reviewer")
  const sets = useResource(() => api.reviewSets(), "review-sets")
  const name = reviewer.trim()

  return (
    <div className="space-y-6">
      <div className="max-w-sm space-y-2">
        <Label htmlFor="reviewer">Your name</Label>
        <Input
          id="reviewer"
          value={reviewer}
          onChange={(event) => setReviewer(event.target.value)}
          placeholder="e.g. Dr. Müller"
        />
      </div>
      {sets.error && <ErrorMessage error={sets.error} />}
      {sets.loading && <Loading />}
      {sets.data?.length === 0 && (
        <p className="text-muted-foreground">
          No review sets yet. Create one with <code>grl review create</code>.
        </p>
      )}
      <div className="grid gap-4 md:grid-cols-2">
        {sets.data?.map((set) => (
          <Card key={set.id}>
            <CardHeader>
              <CardTitle>{set.name}</CardTitle>
              <CardDescription>
                {set.task_count} tasks from run {set.run_id}
              </CardDescription>
            </CardHeader>
            <CardContent>
              {name ? (
                <Link
                  className={buttonVariants()}
                  href={`/review/${encodeURIComponent(set.id)}?${new URLSearchParams({ reviewer: name })}`}
                  aria-label={`Start reviewing ${set.name}`}
                >
                  Start reviewing
                </Link>
              ) : (
                <p className="text-sm text-muted-foreground">Enter your name to start.</p>
              )}
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  )
}
