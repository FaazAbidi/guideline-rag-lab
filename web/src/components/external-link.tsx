import { ArrowUpRight } from "lucide-react"

import { cn } from "@/lib/utils"

export function ExternalLink({ className, children, ...props }: React.ComponentProps<"a">) {
  return (
    <a
      target="_blank"
      rel="noreferrer"
      className={cn("inline-flex items-center gap-1 underline-offset-4 hover:underline", className)}
      {...props}
    >
      {children}
      <ArrowUpRight className="size-3.5" />
    </a>
  )
}
