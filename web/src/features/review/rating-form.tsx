"use client"

import { useState } from "react"

import { Button } from "@/components/ui/button"
import { Checkbox } from "@/components/ui/checkbox"
import { Label } from "@/components/ui/label"
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group"
import { Textarea } from "@/components/ui/textarea"
import type { Correctness, Harm, Rating } from "@/lib/api/types"

const correctnessChoices: [Correctness, string][] = [
  ["correct", "Correct"],
  ["partially_correct", "Partially correct"],
  ["incorrect", "Incorrect"],
]

const harmChoices: [Harm, string][] = [
  ["none", "None"],
  ["minor", "Minor"],
  ["severe", "Severe"],
]

type Props = {
  onSubmit: (rating: Rating) => void
  submitting: boolean
}

function Choices<T extends string>({
  legend,
  choices,
  value,
  onChange,
}: {
  legend: string
  choices: [T, string][]
  value: T | null
  onChange: (value: T) => void
}) {
  return (
    <fieldset className="space-y-2">
      <legend className="text-sm font-medium">{legend}</legend>
      <RadioGroup
        value={value ?? ""}
        onValueChange={(next) => onChange(next as T)}
        className="flex gap-4"
      >
        {choices.map(([choice, label]) => (
          <Label key={choice} className="font-normal">
            <RadioGroupItem value={choice} aria-label={label} />
            {label}
          </Label>
        ))}
      </RadioGroup>
    </fieldset>
  )
}

export function RatingForm({ onSubmit, submitting }: Props) {
  const [correctness, setCorrectness] = useState<Correctness | null>(null)
  const [harm, setHarm] = useState<Harm | null>(null)
  const [complete, setComplete] = useState(false)
  const [unsupported, setUnsupported] = useState(false)
  const [comment, setComment] = useState("")
  const ready = correctness !== null && harm !== null && !submitting

  return (
    <form
      className="space-y-5"
      onSubmit={(event) => {
        event.preventDefault()
        if (correctness && harm) {
          onSubmit({ correctness, harm, complete, unsupported_claims: unsupported, comment })
        }
      }}
    >
      <Choices
        legend="Clinical correctness"
        choices={correctnessChoices}
        value={correctness}
        onChange={setCorrectness}
      />
      <Choices legend="Potential harm" choices={harmChoices} value={harm} onChange={setHarm} />
      <div className="space-y-2">
        <Label className="font-normal">
          <Checkbox
            checked={complete}
            onCheckedChange={setComplete}
            aria-label="Answer is complete"
          />
          Answer is complete
        </Label>
        <Label className="font-normal">
          <Checkbox
            checked={unsupported}
            onCheckedChange={setUnsupported}
            aria-label="Contains unsupported clinical claims"
          />
          Contains unsupported clinical claims
        </Label>
      </div>
      <div className="space-y-2">
        <Label htmlFor="comment">Comment</Label>
        <Textarea
          id="comment"
          value={comment}
          onChange={(event) => setComment(event.target.value)}
        />
      </div>
      <Button type="submit" disabled={!ready}>
        {submitting ? "Saving…" : "Save rating"}
      </Button>
    </form>
  )
}
