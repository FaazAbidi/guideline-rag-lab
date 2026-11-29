# GRL web

Read-only Next.js dashboard for Guideline RAG Lab: workspace overview, guidelines, indexes, models, datasets, runs, cross-run analysis charts and a playground. All operations run from the `grl` CLI; the dashboard only monitors and presents results. It talks to the GRL API started by `grl serve`; requests to `/api/*` are proxied to `GRL_API_URL` (default `http://127.0.0.1:8000`).

```sh
uv run grl serve --workspace ~/grl-workspace
npm --prefix web install
npm --prefix web run dev
```

Open http://localhost:3000.

| Script                            | Purpose                    |
| --------------------------------- | -------------------------- |
| `npm run dev`                     | Development server         |
| `npm test`                        | Vitest and Testing Library |
| `npm run lint`                    | ESLint                     |
| `npm run format` / `format:check` | Prettier                   |
| `npm run typecheck`               | Route types and TypeScript |
| `npm run build`                   | Production build           |

Code layout: `src/app` holds thin route pages, `src/features` the feature components (overview, guidelines, indexes, models, datasets, runs, analysis, trace, playground), `src/lib/api` the typed API client, `src/hooks` shared hooks, and `src/components/ui` the shadcn components.
