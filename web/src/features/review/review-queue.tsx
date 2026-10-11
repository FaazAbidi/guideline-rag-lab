"use client"

import { useState } from "react"

import { ErrorMessage, Loading } from "@/components/status"
import { useResource } from "@/hooks/use-resource"
import { useApi } from "@/lib/api/context"
import type { Rating } from "@/lib/api/types"

import { RatingForm } from "./rating-form"
import { TaskCard } from "./task-card"

type Props = { reviewSet: string; reviewer: string }

export function ReviewQueue({ reviewSet, reviewer }: Props) {
  const api = useApi()
  const [saveError, setSaveError] = useState<Error | null>(null)
  const [saving, setSaving] = useState(false)
  const current = useResource(async () => {
    const task = await api.nextTask(reviewSet, reviewer)
    return task ? { task, view: await api.taskView(task.id) } : null
  }, `${reviewSet}/${reviewer}`)
  const progress = useResource(() => api.progress(reviewSet), `${reviewSet}/${reviewer}`)

  async function save(rating: Rating) {
    if (!current.data) return
    setSaving(true)
    setSaveError(null)
    try {
      await api.rate(current.data.task.id, reviewer, rating)
      current.reload()
      progress.reload()
    } catch (error) {
      setSaveError(error as Error)
    } finally {
      setSaving(false)
    }
  }

  if (current.error) return <ErrorMessage error={current.error} />
  if (current.loading) return <Loading />
  if (!current.data) {
    return (
      <div className="space-y-2">
        <p className="text-lg font-medium">All tasks are done for {reviewer}.</p>
        {progress.data && (
          <p className="text-muted-foreground">
            {progress.data.completed_tasks} of {progress.data.tasks} tasks complete overall.
          </p>
        )}
      </div>
    )
  }

  return (
    <div className="grid gap-6 lg:grid-cols-[2fr_1fr]">
      <TaskCard view={current.data.view} />
      <div className="space-y-4">
        {saveError && <ErrorMessage error={saveError} />}
        <RatingForm key={current.data.task.id} onSubmit={save} submitting={saving} />
      </div>
    </div>
  )
}
