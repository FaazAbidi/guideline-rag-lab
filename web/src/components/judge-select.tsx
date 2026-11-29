import { NativeSelect } from "@/components/native-select"

export function JudgeSelect({
  judges,
  value,
  onChange,
}: {
  judges: string[]
  value: string
  onChange: (value: string) => void
}) {
  if (judges.length === 0) return null
  return (
    <NativeSelect
      aria-label="Judge"
      value={value}
      onChange={(event) => onChange(event.target.value)}
    >
      <option value="">no judge</option>
      {judges.map((judge) => (
        <option key={judge} value={judge}>{`judged by ${judge}`}</option>
      ))}
    </NativeSelect>
  )
}
