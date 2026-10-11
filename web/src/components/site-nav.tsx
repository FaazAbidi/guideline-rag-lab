import Link from "next/link"

const links = [
  { href: "/review", label: "Review" },
  { href: "/runs", label: "Runs" },
  { href: "/playground", label: "Playground" },
]

export function SiteNav() {
  return (
    <header className="border-b">
      <nav className="mx-auto flex max-w-6xl items-center gap-6 px-6 py-3">
        <Link href="/" className="font-semibold">
          Guideline RAG Lab
        </Link>
        {links.map((link) => (
          <Link
            key={link.href}
            href={link.href}
            className="text-sm text-muted-foreground hover:text-foreground"
          >
            {link.label}
          </Link>
        ))}
        <span className="ml-auto text-xs text-muted-foreground">
          Research use only — not for clinical decisions
        </span>
      </nav>
    </header>
  )
}
