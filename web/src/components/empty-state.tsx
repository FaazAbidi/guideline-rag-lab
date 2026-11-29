export function EmptyState({ title, command }: { title: string; command: string }) {
  return (
    <div className="rounded-xl border border-dashed p-10 text-center">
      <p className="font-medium">{title}</p>
      <p className="mt-1 text-sm text-muted-foreground">
        Run <code className="rounded bg-muted px-1.5 py-0.5 font-mono text-xs">{command}</code> from
        the CLI.
      </p>
    </div>
  )
}
