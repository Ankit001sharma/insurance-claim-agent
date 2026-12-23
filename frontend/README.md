# Claim Fighter: web app

React + Vite + TypeScript, Tailwind CSS v4, React Router, TanStack Query. It talks only to the API
(`/api`, proxied to http://localhost:8000 by `vite.config.ts`; set `API_URL` to point it elsewhere,
e.g. `$env:API_URL="http://localhost:8765"; npm run dev`).

```
npm install          # once
npm run dev          # http://localhost:5173 (start the API first, with AGENTS_FAKE=1)
npm run build        # type-check and build to dist/
npm run lint         # oxlint
npm run api:types    # after any API change: regenerates src/api/schema.d.ts from the backend code (CI checks it)
```

Layout: `src/pages/` one file per screen, `src/components/` one component per file, `src/api/` every
call to the server (types come from `schema.d.ts`, never copied by hand), `src/lib/` labels and
form helpers. Dates, deadlines and the length of stay are worked out by the API, never here.
