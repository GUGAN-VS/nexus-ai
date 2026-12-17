# Nexus AI frontend

The web app people use: React, TypeScript, Vite, Tailwind CSS and shadcn/ui (on Base UI).

It started as a copy of the approved prototype in `../prototype/`, without the mock data: the setup, the shadcn
components, the shared components and the helpers. Pages are copied in from the prototype in Phase 7, one at a
time as their APIs are built, and each one swaps the prototype's mock store for calls through `src/lib/api.ts`.
For now the only page is a connection check that shows whether the API is reachable.

## Setup (once)

Needs Node 22 or later. From this folder:

```
npm ci
```

`npm ci` installs the exact versions in `package-lock.json`. Use `npm install <package>` only to add a package.

## Run in development

The backend must be running for the API to answer (see `../backend/README.md`). Then, from this folder:

```
npm run dev
```

Open http://localhost:5173. The dev server forwards every request under `/api` to FastAPI at
http://127.0.0.1:8000 (see `vite.config.ts`), so the API docs are also at http://localhost:5173/api/docs.

## Checks

```
npm run format         # Prettier: rewrite files into the standard layout
npm run lint           # oxlint: likely bugs and React mistakes
npm run build          # type-check with tsc, then build into dist/
npm run format:check   # what CI runs: fails if any file isn't formatted
```

## Layout

```
src/
  main.tsx          entry point: router and global styles
  App.tsx           routes
  index.css         Tailwind and the theme (colours, radius, font)
  lib/api.ts        the API client: every call to the backend goes through it
  lib/api-types.ts  the shapes of the API's JSON, matching the backend's Pydantic schemas
  lib/              other helpers: validation rules, formatting, form-field ids, dialog state
  components/ui/    shadcn/ui components (added with `npx shadcn@latest add <name>`)
  components/       shared components: logo, page header, empty state, status badge, form fields
  pages/            one file (or folder) per screen
```

## Rules

- Call the API only through `api` in `src/lib/api.ts`, never with `fetch` directly.
- When a call fails, show the `ApiError`'s `message` to the user, and check its `code` in code, never the message text (`docs/API.md`).
- Keep API paths relative (`/health`, not `http://127.0.0.1:8000/api/health`), so the same build works
  behind the dev proxy and behind the production reverse proxy.
- No mock data here. The prototype keeps its mocks; this app shows only what the API returns.
