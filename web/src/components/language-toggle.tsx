import { Button } from "@/components/ui/button"

export type Language = "de" | "en"

const languages: [Language, string][] = [
  ["de", "Deutsch"],
  ["en", "English"],
]

export function LanguageToggle({
  value,
  onChange,
}: {
  value: Language
  onChange: (language: Language) => void
}) {
  return (
    <div className="inline-flex rounded-lg border p-0.5" role="group" aria-label="Language">
      {languages.map(([language, label]) => (
        <Button
          key={language}
          size="sm"
          variant={value === language ? "default" : "ghost"}
          aria-pressed={value === language}
          onClick={() => onChange(language)}
        >
          {label}
        </Button>
      ))}
    </div>
  )
}
