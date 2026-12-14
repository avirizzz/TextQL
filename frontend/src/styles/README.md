# Styles

Helpers are Tailwind `@utility` rules, so they also work with `@apply`.
`index.css` maps tokens to Tailwind; `tokens.css` holds theme variables (dark default, `.light` on `<html>`);
`base.css` has the micro-dot matrix + red wash canvas, focus ring, scrollbars, reduced-motion; `components.css` the helpers below.

| Class | Use |
|---|---|
| `.panel` | minimalist neobrutalist card (1px structural border, hard offset shadow, crisp radius); `.panel-header` for its title bar |
| `.glass` | matte solid surface without shadow; `.hairline` 1px border; `.glow` red offset accent shadow |
| `.accent-gradient-text` / `-bg` / `-border` | high-contrast foreground text / signal-red fill / signal-red border |
| `.mono`, `.num` | JetBrains Mono; `.num` adds tabular figures (metrics, rows) |
| `.kbd` | keycap chip; `.eyebrow` tiny uppercase mono label |
| `.status-dot` | `data-status="ok\|warn\|error"`, `data-pulse="true"` for live |
| `.coming-soon` | placeholder panel used by stub features |

Tokens: `--brand-from/to`, `--brand-gradient`, `--brutal-border`, `--brutal-shadow-color`, `--glow`, `--shadow-panel`, plus
shadcn vars (`--background`, `--card`, `--primary` = signal red, `--success`, `--warning`, `--chart-1..5`).
Rules: feature CSS lives next to the component (`@reference "@/index.css";` then `@apply`); keep className
lists short (≤ ~8 utilities); inline `style` only for computed values.
