import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { Label } from "@/components/ui/label"
import type { RunRecord } from "@/lib/api/types"

function split(run: RunRecord) {
  const value = run.config?.split
  return typeof value === "string" ? value : undefined
}

export function defaultSelection(runs: RunRecord[]) {
  const test = runs.filter((run) => split(run) === "test").map((run) => run.id)
  return test.length > 0 ? test : runs.map((run) => run.id)
}

export function RunPicker({
  runs,
  selected,
  onChange,
}: {
  runs: RunRecord[]
  selected: string[]
  onChange: (selected: string[]) => void
}) {
  const presets = [
    { label: "Test split", ids: runs.filter((run) => split(run) === "test").map((run) => run.id) },
    { label: "Dev split", ids: runs.filter((run) => split(run) === "dev").map((run) => run.id) },
    { label: "All", ids: runs.map((run) => run.id) },
    { label: "None", ids: [] },
  ].filter((preset) => preset.label === "None" || preset.ids.length > 0)

  return (
    <fieldset className="space-y-3">
      <legend className="text-sm font-medium">Runs included</legend>
      <div className="flex flex-wrap items-center gap-2">
        {presets.map((preset) => (
          <Button
            key={preset.label}
            type="button"
            size="sm"
            variant="outline"
            onClick={() => onChange(preset.ids)}
          >
            {preset.label}
            {preset.label !== "None" && (
              <span className="text-muted-foreground tabular-nums">{preset.ids.length}</span>
            )}
          </Button>
        ))}
        <span className="text-sm text-muted-foreground">
          {selected.length} of {runs.length} selected
        </span>
      </div>
      <details className="rounded-md border px-3 py-2">
        <summary className="cursor-pointer text-sm text-muted-foreground select-none">
          Choose individual runs
        </summary>
        <div className="mt-3 grid max-h-72 gap-x-6 gap-y-2 overflow-y-auto md:grid-cols-2">
          {runs.map((run) => (
            <Label key={run.id} className="min-w-0 font-mono text-xs font-normal">
              <Checkbox
                aria-label={run.id}
                checked={selected.includes(run.id)}
                onCheckedChange={(checked) =>
                  onChange(checked ? [...selected, run.id] : selected.filter((id) => id !== run.id))
                }
              />
              <span className="truncate" title={run.id}>
                {run.id}
              </span>
            </Label>
          ))}
        </div>
      </details>
    </fieldset>
  )
}
