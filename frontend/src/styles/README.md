# Styles

Helpers are Tailwind `@utility` rules, so they also work with `@apply`.
`index.css` maps tokens to Tailwind; `tokens.css` holds theme variables (dark default, `.light` on `<html>`);
`base.css` has the grid canvas, focus ring, scrollbars, reduced-motion; `components.css` the helpers below.

| Class | Use |
|---|---|
| `.panel` | glass card (blur, hairline, shadow, radius-xl); `.panel-header` for its title bar |
| `.glass` | glass surface without radius/shadow; `.hairline` 1px border; `.glow` accent halo |
| `.accent-gradient-text` / `-bg` / `-border` | cyan→violet brand gradient on text / fill / border |
| `.mono`, `.num` | JetBrains Mono; `.num` adds tabular figures (metrics, rows) |
| `.kbd` | keycap chip; `.eyebrow` tiny uppercase mono label |
| `.status-dot` | `data-status="ok\|warn\|error"`, `data-pulse="true"` for live |
| `.coming-soon` | placeholder panel used by stub features |

Tokens: `--brand-from/to`, `--brand-gradient`, `--glass-bg/border/blur`, `--glow`, `--shadow-panel`, plus
shadcn vars (`--background`, `--card`, `--primary` = cyan, `--success`, `--warning`, `--chart-1..5`).
Rules: feature CSS lives next to the component (`@reference "@/index.css";` then `@apply`); keep className
lists short (≤ ~8 utilities); inline `style` only for computed values.
