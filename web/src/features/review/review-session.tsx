"use client"

import Link from "next/link"
import { useParams, useSearchParams } from "next/navigation"

import { ReviewQueue } from "./review-queue"

export function ReviewSession() {
  const { reviewSet } = useParams<{ reviewSet: string }>()
  const reviewer = useSearchParams().get("reviewer")?.trim()

  if (!reviewer) {
    return (
      <Link className="underline underline-offset-4" href="/review">
        Choose a reviewer name
      </Link>
    )
  }

  return (
    <div className="space-y-4">
      <p className="text-sm text-muted-foreground">Reviewing as {reviewer}</p>
      <ReviewQueue reviewSet={reviewSet} reviewer={reviewer} />
    </div>
  )
}
