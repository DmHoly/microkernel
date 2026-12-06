# µKernel Design System and brand guidelines

Status: **implemented in the Core for v0.2.x** except where a section says "planned". The live reference is [`design/specimen.html`](design/specimen.html), a static page that applies the same tokens (open it in a browser; the button toggles light/dark). The Core implementation is `src/ukernel/static/ui.css` (tokens and components), `shell.js` (shell, navigation, theme) and `sdk.js` (component helpers).

What exists today: the three token layers, light and dark themes, the tree-shaped navigation with breadcrumb, the icon sprite, `ui.pageHeader`, `ui.stat`, `ui.table`, `ui.badge`, `ui.button`, `ui.tabs`, `ui.emptyState`, toasts with a tone, chart components in the `data` branch, and a brand-contrast check in `ukernel check`. Planned: modal and drawer, skeleton loaders, a field helper for forms, the `compact` density mode, self-hosted font loading, and `ukernel lint-ui`.

## 1. Principles

1. **The Core is neutral, the Soft is the brand.** Neutrals, spacing, type and components are identical in every product; the Soft contributes one hue, a radius and optionally a font. This is what makes two µKernel products feel like one family while looking different.
2. **The tree is visible.** Soft → Branch → Leaf is the product's mental model, so the UI shows it: indented navigation with a guide line, a breadcrumb in the top bar, and kind badges where useful (for example `leaf · ml`).
3. **Data first.** Dense but calm: hairline borders instead of heavy shadows, tabular numbers, one accent color used sparingly (active item, primary action, focus ring, links, chart highlight).
4. **Accessible by default.** WCAG AA contrast, visible focus ring, 40px minimum control height, status never conveyed by color alone, `prefers-reduced-motion` honored.
5. **Self-contained.** System fonts, inline SVG icons, no CDN and no web font: works offline and sends no request to third parties.

## 2. Token architecture

Three layers. Plugins may only read layer 2.

| Layer | Who sets it | Examples |
|---|---|---|
| 1. Brand inputs | the **Soft** (`[theme]` in `soft.toml`) | `brand`, `brand_dark`, `radius`, `font` |
| 2. Semantic tokens | the **Core**, derived from layer 1 | `--primary`, `--primary-soft`, `--surface`, `--text`, `--success`, `--series-1` |
| 3. Component tokens | each **component**, private | `--btn-height`, `--tab-pad` |

Why separate inputs from outputs: a derived value such as `--primary-soft` must be recomputed wherever a Soft scope is declared, and the dark theme must be able to swap the brand color without fighting inline styles. The Soft writes `--brand` and `--brand-dark`; the Core computes `--primary` from them per mode.

Backward compatibility: the earlier `[theme]` keys keep working. `primary` is an alias of `brand`; `background`, `surface`, `text`, `muted`, `border` still override the light theme (dark mode always uses the Core palette); `radius`, `font`, `space` are unchanged.

```toml
[theme]
brand = "#1D4ED8"        # required for a custom identity
brand_dark = "#7AA2FF"   # optional; derived if omitted
radius = "6px"           # optional: 6px sharp ... 16px soft
font = "Inter, system-ui, sans-serif"   # optional; self-hosted only
```

## 3. Color

**Neutrals** (identical in every product; light / dark)

| Token | Light | Dark | Use |
|---|---|---|---|
| `background` | `#F6F7F9` | `#0E1116` | app canvas |
| `surface` | `#FFFFFF` | `#161B22` | cards, shell, inputs |
| `surface-2` | `#EEF1F5` | `#1D232C` | wells, hover, kanban columns |
| `border` | `#E3E6EB` | `#2A313B` | hairlines |
| `border-strong` | `#C9CED6` | `#3A4350` | inputs, table header |
| `text` | `#131A26` | `#E8ECF2` | primary text (17:1 / 14.6:1) |
| `muted` | `#5B6577` | `#98A2B3` | secondary text (≥ 5.2:1 / ≥ 6.1:1) |

**Brand.** One hue per Soft; the Core derives `--primary-hover` (mixed with black), `--primary-soft` (9% over the surface, for active nav and `branch` badges) and `--primary-ring` (focus). Rules: white text on the brand color must reach 4.5:1 in light mode; dark mode uses `brand_dark` (or a lightened mix) with near-black text. Reference brands, all measured:

| Brand | Light | Dark | White on light |
|---|---|---|---|
| Kernel teal (default) | `#0F766E` | `#2DD4BF` | 5.5:1 |
| Cobalt | `#1D4ED8` | `#7AA2FF` | 6.7:1 |
| Ember | `#C2410C` | `#FB8F5A` | 5.2:1 |
| Violet | `#4F46E5` | `#A5A0FF` | 6.3:1 |

Brand budget: the brand color covers at most about 10% of the screen.

**Status** (fixed, never themed by the Soft): success `#006C10`/`#53C556`, warning `#8A5A00`/`#FBB315`, danger `#B42318`/`#F97066`, info `#1D4ED8`/`#7AA2FF` (text on its tinted `-bg`, ≥ 5.9:1 light, ≥ 6.2:1 dark). Always an icon plus a label.

**Data-viz** (`--series-1..8`): the eight-hue categorical palette from the data-viz method, in fixed order and never cycled (blue, orange, aqua, yellow, magenta, green, violet, red; light and dark steps). It is independent of the Soft's brand so a chart means the same thing in every product. A ninth series folds into "Other". For scatter, bubble and small multiples, cap at three series. Four light-mode hues (orange, aqua, yellow, magenta) sit below 3:1 on white, so those charts need direct labels or a table view. Never a dual axis; sequential means one hue light to dark; diverging means blue and red around a gray midpoint.

Note on validation: this palette is the documented reference palette of the data-viz method, adopted unchanged. The neutral, brand and status contrasts above were computed for this proposal. The palette validator script was not run (it needs Node, absent on this machine); run it in CI before the palette is frozen.

## 4. Typography

System sans by default: `ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif`. Numbers in data use the mono stack with tabular figures.

| Role | Size / weight | Use |
|---|---|---|
| display | 32 / 700, −0.03em | landing and empty-product screens |
| title | 24 / 700, −0.02em | page title |
| heading | 16 / 600 | card titles |
| body | 16 / 400, line-height 1.5 | prose |
| dense | 14 / 400–600 | tables, forms, navigation |
| caption | 12 / 400–600 | metadata, axis ticks; never smaller |

A Soft may set `font`, but it must be self-hosted (no remote font URL).

## 5. Space, shape, depth, motion

- **Spacing**: 4px grid: 4, 8, 12, 16, 24, 32, 48. Page padding 24, card padding 24, gap between cards 16.
- **Radius**: Soft sets `--radius` (default 10). Small controls use 60% of it, cards 140%.
- **Depth**: borders first. Elevation 1 is a hairline shadow (cards), elevation 2 is for toasts, menus and modals only. In dark mode shadows become a 1px light ring.
- **Density**: `compact` (dashboards, 32px controls) and `comfortable` (40px, default), set per Soft.
- **Motion**: 120ms (hover, press), 200ms (state changes), 320ms (panels). Ease-out on enter, exit faster than enter. Animate `transform` and `opacity` only. Everything collapses to instant under `prefers-reduced-motion`.
- **Breakpoints**: 640 (sidebar collapses), 1024, 1440. Content max width 1200.

## 6. Iconography

Inline SVG sprite, 24px grid, 1.75 stroke, round caps, rendered at 20px (12px inside badges). No emoji, no icon font. Each module declares its icon in its manifest by name (`Module(..., icon='database')`, default `folder` for a branch and `box` for a leaf). The Core ships a named set: `tree`, `database`, `trend`, `report`, `folder`, `kanban`, `table`, `chart`, `box`, `user`, `plus`, `check`, `circle-check`, `warn`, `info`, `x`, `search`, `upload`, `download`, `trash`, `arrow-left`, `arrow-right`, `chevron-right`, `grip`, `logout`, `sun`, `moon`. Letting plugins register their own icons is planned.

## 7. Logo and identity

The µKernel mark is the product's tree: one root node, two children, joined by rounded strokes, white on a rounded square filled with the product's brand color (so each Soft inherits a recolored mark). Wordmark: "µKernel" in the system sans, 700, −0.02em. In the shell, the Soft's name replaces the wordmark and the mark stays as a small signature. Minimum clear space equals the node diameter.

## 8. Component catalog

**Core** (every product gets them): app shell with tree navigation and breadcrumb, page header, card, button (primary, secondary, ghost, danger; 32 and 40px), input, select, textarea, tabs/segmented control, badge (neutral, branch, status tones), stat tile, table with tabular numbers, toast with tone, empty state, progress bar. Planned: field (label, helper, error), modal and drawer, skeleton loader, sortable and sticky-header table.

**Branch-provided business components**: charts (scatter, bar, sparkline) belong to the `data` branch, not the Core, because the kernel must stay free of business logic. They are colored exclusively by `--series-*` and `--grid` / `--axis` tokens. The chart components give every mark a hover tooltip (also on keyboard focus) and a text title. The rules for chart pages are: a legend for two or more series, a table view of the same data (the Data page is the table behind the regression and reporting charts), and direct labels for four series or fewer. The catalog pages follow them; the components do not enforce them.

## 9. Rules for plugin authors

1. Use only layer 2 tokens. No hex or rgb values in plugin CSS or JS.
2. Scope every selector under `[data-module="<id>"]`; never style `body`, `h1` or the shell.
3. Reuse Core components; do not restyle them. Branches may add business components, leaves compose them.
4. Every interactive element has a visible focus state and an accessible name; icon-only buttons carry an `aria-label`.
5. Loading, empty and error states are mandatory for any async view.

Enforcement: `ukernel check` already fails a Soft whose `brand` does not reach 4.5:1 against white, or whose `brand_dark` does not reach 4.5:1 against both the dark surface and the dark ink. Planned: a `ukernel lint-ui` command, run in CI, that fails on raw color literals and global selectors in plugin assets.

## 10. Rollout

Done: tokens and shell in the Core, SDK components, chart components in the `data` branch, the five catalog plugins and the examples rebuilt on top of them, README visuals regenerated, brand-contrast check.

Remaining: the planned items listed at the top (modal/drawer, skeletons, field helper, compact density, font loading, `ukernel lint-ui`), and running the data-viz palette validator in CI before the palette is frozen.
