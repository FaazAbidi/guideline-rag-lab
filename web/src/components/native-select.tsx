import { cn } from "@/lib/utils"

export function NativeSelect({ className, ...props }: React.ComponentProps<"select">) {
  return (
    <select
      className={cn(
        "h-8 rounded-lg border border-input bg-background px-2 text-sm outline-none focus-visible:ring-3",
        className,
      )}
      {...props}
    />
  )
}
