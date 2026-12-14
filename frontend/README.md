# TextQL frontend

React 19 + Vite + TypeScript (strict) + Tailwind v4 + shadcn/ui (radix). Proxies `/api` and `/ws` to `localhost:8000`.

## Commands
- `npm run dev` dev server on :5173 (backend must run on :8000; log in with the admin user)
- `npm run build` typecheck + production build · `npm run lint` ESLint (flat config)
- Add UI: `npx shadcn@latest add <name>`; fx via registry URLs (see `src/components/fx`)

## Structure
- `src/lib` api.ts (one typed fn per endpoint), http.ts (fetch/CSRF/ApiError), sse.ts (`streamEvents`), types.ts
- `src/stores` session, workspace (editor SQL/results/chart/highlight/tab/terminalQueue), chat (threads + live runs), ui (theme)
- `src/components/ui` shadcn · `fx` Aceternity/Magic UI/React Bits (vendored, relaxed lint) · `layout` shell
- `src/features/<area>` owned by one task each; `src/pages` route pages; `src/styles` design tokens + helpers

## Styling rules
- Tokens and helper classes (`.panel`, `.glass`, `.accent-gradient-text`, `.mono`, ...) are in `src/styles/README.md`.
- Feature styles go in co-located `.css` files starting with `@reference "@/index.css";`, then `@apply`.
- className lists stay short (~8 utilities); inline `style` only for computed values; files ≤250 lines.
- Dark is default; theme toggles `.dark`/`.light` on `<html>` via `useUiStore`.
