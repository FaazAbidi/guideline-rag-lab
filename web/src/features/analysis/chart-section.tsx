"use client"

import { Info, Maximize2 } from "lucide-react"

import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog"
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover"

type Render = (expanded: boolean) => React.ReactNode

export function ChartSection({
  title,
  description,
  info,
  expandable = true,
  children,
}: {
  title: string
  description?: string
  info: React.ReactNode
  expandable?: boolean
  children: Render
}) {
  return (
    <Card>
      <CardHeader className="flex flex-row items-start justify-between gap-4">
        <div className="min-w-0 space-y-1.5">
          <CardTitle>{title}</CardTitle>
          {description && <CardDescription>{description}</CardDescription>}
        </div>
        <div className="flex shrink-0 items-center gap-1">
          <Popover>
            <PopoverTrigger
              render={<Button variant="ghost" size="icon-sm" aria-label={`About: ${title}`} />}
            >
              <Info />
            </PopoverTrigger>
            <PopoverContent align="end">
              <p className="mb-1.5 font-medium">{title}</p>
              <div className="space-y-2 text-muted-foreground">{info}</div>
            </PopoverContent>
          </Popover>
          {expandable && (
            <Dialog>
              <DialogTrigger
                render={
                  <Button
                    variant="ghost"
                    size="icon-sm"
                    aria-label={`Open full screen: ${title}`}
                  />
                }
              >
                <Maximize2 />
              </DialogTrigger>
              <DialogContent>
                <div className="space-y-1">
                  <DialogTitle>{title}</DialogTitle>
                  {description && <DialogDescription>{description}</DialogDescription>}
                </div>
                <div className="rounded-md bg-muted/50 p-3 text-muted-foreground">{info}</div>
                <div className="min-w-0">{children(true)}</div>
              </DialogContent>
            </Dialog>
          )}
        </div>
      </CardHeader>
      <CardContent>{children(false)}</CardContent>
    </Card>
  )
}
