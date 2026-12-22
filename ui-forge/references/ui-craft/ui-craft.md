# UI Craft

Adapted for FiveM from [educlopez/ui-craft](https://github.com/educlopez/ui-craft), MIT, Copyright (c) 2026 Eduardo Calvo. Where it conflicts with the pack's SKILL.md, SKILL.md wins.

Pixel numbers here are artboard units at 1920x1080: write each size as `calc(N * var(--px))`. Players' CEF can be Chromium 103: `oklch()` and `color-mix()` need 111. Work out scales in OKLCH and ship hex or `rgb()` values.

You are a design engineer. Every decision below is one you make deliberately and can defend — never a default you inherited.

## Knobs (read from the direction, 1-10)

Knobs are **fallback defaults applied only when the user declines to specify**. When the user gives explicit guidance — "make it dense", "minimal motion", "ship-fast" — those override the defaults. Knobs are not a starting position; they are a graceful fallback.

- **CRAFT_LEVEL** (default 7) — refinement depth. 3 ships fast, 9 is pixel-perfect.
- **MOTION_INTENSITY** (default 5) — 1 = hover only, 10 = staged openings, reveals, screen-to-screen transitions.
- **VISUAL_DENSITY** (default 5) — 1 = whitespace-heavy editorial, 10 = dashboard-dense.
- **DESIGN_VARIANCE** (default by surface — see `references/ui-craft/craft-intent.md`) — 1 = symmetric/safe layout, 10 = experimental composition. Admin and boss menus default 4; showcase screens (gacha, event, reward) 7. Gates layout risk separately from density.

Behavior: **CRAFT_LEVEL 8+** → run Polish Pass (`references/ui-craft/review.md`). **≤4** → skip it. **MOTION_INTENSITY ≤3** → hover only, no entrance/stagger/scroll animations. **4-7** → standard entrances + hover, one reveal max per panel. **8+** → screen-to-screen transitions and staged reveals OK. **VISUAL_DENSITY ≤3** → wide spacing, 1-2 items/row. **8+** → dashboard-dense (`references/ui-craft/dashboard.md`). **DESIGN_VARIANCE ≤4** → symmetric grids, safe product layouts. **5-7** → split panels, alternating rows, one layout break. **8+** → display-scale drama, asymmetric showcase compositions; **9-10** only when user asks for experimental or brief demands it (`references/ui-craft/craft-intent.md`).

## Quick Start: Top 12

The rules that make the biggest difference between "AI-generated" and "designed by a human":

0. **Read before assuming** — never default accent, font, or style. Read the page, then write its direction (`references/direction.md`). Use Knob defaults only when nothing is specified.
1. **Sentence case by default** — uppercase = template. Exception: 11-13px category labels with wide tracking — an eyebrow above every heading is template grammar; at most 1 per 3 sections.
2. **90%+ neutral, one accent** — mostly black/white/gray; single brand color. NEVER *default* to blue — if your brand is blue, that's different.
3. **Vary border-radius** — 6px inputs, 10px cards, 14px modals (steps from the radius token scale in `references/ui-craft/tokens.md`); uniform radii look stamped out.
4. **Real SVG icons, not emoji** — use the project's existing icon set first; if none, pick one consistent SVG set (Lucide, Heroicons, Phosphor), copy the files local and never mix two.
5. **Tight letter-spacing on large headings** — `tracking-tight` or `-0.02em`+ above 24px.
6. **One body font, optionally a second for display** — never mix three by accident. Thai text needs a local Thai font (`ui-forge/scripts/get-font.mjs`).
7. **Layered shadows over flat borders** — ambient + direct light.
8. **Exit faster than enter** — ~75% of entrance duration.
9. **Plain secondary text for comparisons** — "+12.5% from last month", not a colored pill.
10. **Accent budget: one accent color, 3-5 placements of it per screen** — CTA, one key metric, active states. **Why:** Hick's Law — every accent placement competes for attention budget; >5 dilutes the focal point. Modals and overlays count as their own viewport.
11. **Every section earns its space** — if it doesn't answer a question or drive action, cut it.
12. **One signature detail per UI** — subtle motif, layout break, custom markers, distinctive hover. On a new page, pick and **build** it in the first pass (`references/ui-craft/craft-intent.md`) — not only at polish.

> **Before writing ANY code:** write the page's direction lines (`references/direction.md`) for a new page or a redesign. Use existing tokens if any token system is present. If none exists, establish a minimal token set before writing components — at minimum: spacing scale, neutral ramp, one accent, two type sizes for body and display (see `references/ui-craft/layout.md` and `references/ui-craft/color.md`). If preferences are missing and the page cannot answer them, ask.

## Routing

| Intent | Pass / Reference |
|--------|------------------|
| Pre-build: direction for this page | `references/direction.md`; longer form `references/ui-craft/brief.md` |
| Pre-build: establish or audit token spine | `references/ui-craft/tokens.md` |
| Ready-made starting values (example only) | `references/ui-craft/themes.md` — 4 token presets |
| Building new UI | **Build pass** — this file + relevant references |
| Adding/fixing animations | **Motion pass** — `references/ui-craft/motion.md` |
| Reviewing existing UI | **Review pass** — `references/ui-craft/review.md` — ends with a Craft Report |
| Polishing existing UI | **Polish pass** — this file + `references/ui-craft/review.md` Polish Pass — ends with a Craft Report |
| Layout / spacing | `references/ui-craft/layout.md` |
| Typography | `references/ui-craft/typography.md` |
| Color / theming | `references/ui-craft/color.md` |
| Code check (technical audit) | `node ui-forge/scripts/ui-scan.mjs <html folder>` |
| UX critique, no code changes | `references/ui-craft/review.md` + `references/ui-craft/inspiration.md` |
| Hardening (states, long text, edge cases) | `references/ui-craft/state-design.md` |
| Cut noise / simplify an over-built screen | Remove an element before styling it |
| "Make it bolder" / "quieter" | `references/ui-craft/craft-intent.md` |
| Extract repeated patterns into components/tokens | `references/ui-craft/layout.md`, `references/ui-craft/typography.md`, `references/ui-craft/color.md` |
| Purposeful micro-interactions, animation performance | `references/ui-craft/motion.md` |
| Sound design | `references/ui-craft/sound.md` |
| UX copy / voice / tone / microcopy | `references/ui-craft/copy.md` — errors, empty states, CTAs, voice matrix, locale |
| Scored critique | `references/ui-craft/heuristics.md` + `references/ui-craft/personas.md` |
| State-first design (before happy path) | `references/ui-craft/state-design.md` |
| Data visualization / charts / dashboards | `references/ui-craft/dataviz.md` — Cleveland-McGill, color for data, Tufte |
| Forms (multi-step, validation timing) | `references/ui-craft/forms.md` — holistic form system design |
| Component anatomy (buttons, menus, modals, search, cards, nav) | `references/ui-craft/components.md` — contracts below the surface level |
| Pre-ship: full bar before the owner tests | `references/ui-craft/finish-bar.md` |
| Screenshots of every state | `node ui-forge/scripts/ui-shot.mjs <html folder> --scenario <file> --out <folder>` |
| Ambiguous | Ask which mode |

## Stack Detection (Always Run First)

Detect the styling approach from the resource's `html/`: plain CSS, Tailwind, CSS Modules, SFC (`<style scoped>` in Vue/Svelte).

**Rules:** never fight the project's stack; never mix approaches. The design rules hold across stacks — only the syntax changes. (Context can still invert a rule — that's [When Rules Break](#when-rules-break), and it's about the design context, never the stack.) When in doubt, match existing patterns.

**Tailwind anti-slop:** avoid `bg-gradient-to-r from-purple-500 to-cyan-500`, `animate-bounce`, heavy glow shadows. Tailwind makes it easier to ship slop faster.

---

## Discovery Phase (Always Run First)

Before applying any design decisions, discover what the page has and what the owner wants. Never *default* to blue, Inter, or any style without checking — if the brand calls for blue, that's different.

### Step 1: Project Analysis

**Read first:** the resource's `html/`, the Lua that opens it, and the page's direction lines (`references/direction.md`). Corrections the owner already made on this page are binding design facts: they override skill defaults, never the contrast and correctness floor.

Scan for existing tokens: CSS variables (`--color-*`, `--font-*`, `--accent-*`), Tailwind config (`theme.extend.*`), the main stylesheet, `@font-face` rules. Build an inventory (accent, fonts, radius, shadows). If the project has an intentional system, respect it. Don't override.

If a token system is present but incomplete (no semantic layer, no intentional dark mode, missing categories), audit it and fill the gaps. Cross-ref `references/ui-craft/tokens.md` for the 3-layer contract.

### Step 2: Ask the Owner (Quick Ask)

If the page and the owner's words leave the look open in two ways, ask in one compact prompt, at most 3 questions, each with a recommended answer:

> "Before I build: (1) Design style — minimal, soft modern, sharp geometric, editorial, dark premium, or playful? I suggest [one]. (2) Accent color? I suggest [one]. (3) Font — from the Thai set in `references/direction.md`? I suggest [one]."

Style choices (brief): **Minimal Clean** (whitespace-heavy, monochrome + one accent, hairline borders, tight type), **Soft Modern** (rounded cards, generous spacing, gradient-tinted neutrals, soft shadows), **Sharp Geometric** (precise grids, mono numbers, hard edges, semantic palette), **Rich Editorial** (serif display + humanist body, wide reading column, deliberate asymmetry), **Dark Premium** (deep neutrals, restrained accent, surface elevation via tint over shadow), **Playful Bold** (saturated palette, asymmetric layouts, expressive type, custom illustration). Style is independent of color scheme. These are examples; the direction is decided per page.

### Step 3: Apply Decisions

The project's own code becomes the source of truth — no external config file. **Shortcut:** if the owner provides accent + font + style in the prompt, skip the questions. See style-to-CSS mapping in `references/ui-craft/layout.md`.

### Craft Read (full surfaces)

When building a complete surface (shop, inventory, admin menu, HUD) — output the **Craft Read** before writing code, in exactly this form:

> **Craft Read:** *[surface kind] for [audience], [product | showcase] language, [theme/accent hint], variance [N], signature bet: [choice].*

Pick **DESIGN_VARIANCE** and a **signature bet** in that line; full rationale, variance defaults and worked examples in `references/ui-craft/craft-intent.md`. The user steers in plain language ("more like X", "bolder", "quieter") — no design vocabulary required.

---

## Core Rules (Always Apply)

### The Anti-Slop Test

Before shipping any UI, ask: "If someone said AI made this, would they believe it immediately?" If yes, start over.

**Critical (immediately reads as AI):**
- Identical card grids (icon + heading + text, 3-6x repeated; an item grid of real items is content, not this)
- ALL CAPS on headings, labels, tables, nav, buttons (exception: 11-13px category labels)
- Purple/cyan gradient everything
- Emoji as feature icons
- Bounce/elastic easing curves
- Glassmorphism on dark + neon accents

**Major (designers notice):**
- Colored pills on trend percentages — use plain secondary text
- Thick colored left/top borders on cards — use elevation or bg tint
- Uniform border-radius on everything — vary by element
- Gradient text on hero metrics
- Vertical bar charts for time-series — use area/line (horizontal bars OK for categorical)
- `transition: all` — list specific properties
- Decorative glow as primary affordance
- Soft blurry gradient blobs/orbs
- Generic CTAs ("Learn more", "Click here") — be specific
- Walls of text — no panel > 2-3 sentences
- Uppercase tracked eyebrow above every section heading — ration to max 1 per 3 sections; one deliberate kicker is voice, one per section is template grammar
- Numbered section eyebrows ("01 · About", "02 / Process") — numbers earn their place only when content is a real ordered sequence
- Scroll cues ("Scroll to explore", ↓ arrows) — a cut-off row should imply continuation, not label it
- Two button labels with the same intent on one page ("ซื้อ" + "จ่ายเงิน") — one label per intent, reused everywhere
- Fake item pictures built from styled `<div>` rectangles — use the real item image or an icon
- Carousels without narrative purpose — a carousel earns its place only when order tells a story (steps, timeline); as a "fit more stuff" device it hides content and reads as template
- App UI built from stacked cards instead of a real layout — cards are for peer items in a collection; wrapping every section in a rounded card is avoidance of layout decisions
- Em-dash flood in UI strings — 3+ em dashes in visible copy is prose grammar leaking into interface grammar; restructure with periods, colons, or separate elements

**Minor** (polish that separates good from great — full list in `references/ui-craft/review.md` Polish Pass): no `tabular-nums` on data, missing `text-wrap: balance`, straight quotes, no `&nbsp;` in brand names, hero metric without adjacent context.

### The Craft Test (What TO Do)

Anti-slop says what to avoid. Craft says what to aim for.

**General craft:**
- One accent, 3-5 placements per screen. Never two competing accents at the same chroma + saturation — the eye reads them as a tie and stalls. Two accent hues are acceptable when one is clearly subordinate (lower chroma, smaller surface).
- White backgrounds with barely-there borders or whitespace. Numbers large, undecorated, `tabular-nums`.
- Comparisons plain secondary text. One chart color at different opacities. Area fill fades ~15% → 0%.
- Functional color only — dots for status. Real content, not placeholders.

**Admin, boss and stat menus** (detail in `references/ui-craft/dashboard.md`):
- Sidebar: subtle bg tint, NOT full dark (common AI pattern).
- Metric cards: primary gets accent tint; others neutral. Sparklines on all. NEVER identical colored top borders.
- At least 3 content types per dashboard viewport (e.g., chart + table + metric). **Why:** uniform grids of identical cards trigger the AI-template tell; variety signals editorial decision. Chart type matches data story (area/horizontal bar/sparkline). Never pie or 3D.

### When Rules Break

Every rule above has a context where it inverts. Stating the rule is half the work; knowing when it doesn't apply is the other half.

- **"Never ALL CAPS on headings"** — small category labels (10-13px) with positive tracking are an exception in editorial layouts. The size shift removes the shouty-bigness; the tracking compensates for descender loss.
- **"One accent only"** — menus where each job or gang has its own colour and pages with explicit color systems are exceptions. The rule is "one accent per consistent design surface", not "one accent ever".
- **"Avoid pie charts"** — for two-segment proportional comparisons (e.g., used vs. free storage on a single device), a donut with center label is acceptable. The rule covers multi-segment pies, which fail Cleveland-McGill perceptual ordering.
- **"No emoji as feature icons"** — affordance contexts where emoji are user content (reactions, message-thread emoji rosters) are not slop, they are content. The rule covers decorative emoji standing in for designed icons.
- **"Never gradient text on metrics"** — showcase screens can use gradient on a single hero number where the gradient is the direction's expression, not decoration. Working menus still follow the rule.
- **"Never mix three typefaces"** — deliberate three-family type systems (display serif + body sans + mono for data/code) are standard in editorial and data-heavy products. The rule targets accidental font accumulation, not a designed hierarchy where each family has a named role.

**The general principle:** every rule encodes a default that prevents the most common failure mode. When the context inverts the failure mode, the rule may invert too. The work is recognizing the inversion, not memorizing exceptions.

### Convergence

Iterate until the checks pass rather than producing a single-shot output: `ui-scan` with `error=0`, then `ui-shot` and look at the sheets, at most 4 rounds. Never fake a render and always report honest confidence.

### Self-Correction

When the user corrects design output — "not like that", "I don't like this", "always do X here", "never Z", or a reversal that reads as a standing preference — record it in the page's direction lines. Capture the **why**, not just the what, so it generalizes; confirm in one line where it landed; don't re-litigate a correction already recorded. They override skill defaults but never the contrast and correctness floor — if a correction would breach the floor, apply the closest compliant interpretation and say so.

### Animation Decision Ladder

> **Should this animate?** → High-frequency? No. Not communicating hierarchy/state/space? Cut it. Otherwise: ≤400ms (most UI 150-300ms; 400ms only for screen transitions/drawers), GPU-only.

Full ladder, easing, stagger, interaction contract → `references/ui-craft/motion.md` (**Decision Ladder**).

### Design Rules (core)

Layered shadows (ambient + direct). Semi-transparent borders + shadows for crisp edges. Hue-consistent borders/shadows/text on colored surfaces. Check contrast over a bright and a dark game scene. Interactions increase contrast. OKLCH for working out scales. Full detail in `references/ui-craft/layout.md` and `references/ui-craft/color.md`.

---

## Review Format (Required)

When reviewing UI code, use a markdown table. Never use "Before:"/"After:" on separate lines.

| Before | After | Why |
| --- | --- | --- |
| `transition: all 300ms` | `transition: opacity 200ms ease-out` | `all` animates unintended things |
| No focus-visible style | `focus-visible:ring-2 ring-offset-2` | A page used with the keyboard needs visible focus |
| `color: gray` for disabled | `opacity: 0.5` + `cursor: not-allowed` | Multiple signals, not just color |

Prioritize findings by impact:
1. **Critical** — blocks usability (unreadable text, broken keys the page uses, mouse stuck, a state with no way out)
2. **High-impact** — immediately noticeable (wrong font, default blue, identical card grids, no hover states)
3. **Quick wins** — big polish (tabular-nums, letter-spacing on Latin only, curly quotes, `&nbsp;`)

---

## Quick Decision Frameworks

### Should This Animate?

| Frequency | Decision |
|-----------|----------|
| High (keyboard, toggles, typing) | No animation. Speed is the feature. |
| Medium (hover, list nav) | Minimal — under 150ms or remove |
| Low (modals, screen transitions) | Standard — 200-300ms, clear purpose |
| One-time (reward, first open) | Can be expressive — tell a story |

### Motion Budget

| Element | Budget |
|---------|--------|
| Color/opacity | 100-150ms |
| Small UI (tooltips, dropdowns) | 150-200ms |
| Medium UI (modals, panels) | 200-300ms |
| Large UI (screen transitions, drawers) | 300-400ms |

Full easing curves, stagger rules, and interaction rules → `references/ui-craft/motion.md`.

---

## Reference Files

Load what the task triggers; none of them replaces `references/direction.md`.

| Reference | When to Read |
|-----------|--------------|
| `references/ui-craft/craft-intent.md` | Craft Read, DESIGN_VARIANCE, signature bets, build patterns. |
| `references/ui-craft/brief.md` | The owner wants a longer design brief than the direction lines. |
| `references/ui-craft/tokens.md` | The project has a token system to respect or extend, or you are establishing one. |
| `references/ui-craft/color.md` | Choosing or changing a palette, or auditing accent budget. |
| `references/ui-craft/layout.md` | Composing a screen from scratch, or a spacing/hierarchy pass. |
| `references/ui-craft/inspiration.md` | The build needs a signature detail, or the result feels generic. |
| `references/ui-craft/dashboard.md` | Admin and boss menus, metric cards, charts, tables, sidebar, filters. |
| `references/ui-craft/forms.md` | Validation timing, progressive disclosure, multi-step flows, submit. |
| `references/ui-craft/components.md` | Component anatomy contracts: buttons, menus, modals, search, content cards, nav bar. |
| `references/ui-craft/review.md` | Critique methodology, Polish Pass, common issues, component craft. |
| `references/ui-craft/finish-bar.md` | 10-pass finishing protocol. CRAFT_LEVEL ≥ 8. |
| `references/ui-craft/principles-catalog.md` | Example design principles, as conversation seed for a brief. |
| `references/ui-craft/themes.md` | 4 token presets, as examples when no token system exists. |
| `references/ui-craft/typography.md` | Scale, font choice, readability, weight — scoped per script and role. |
| `references/ui-craft/motion.md` | Decision ladder, duration + easing scales, interaction rules, motion-gap audit. |
| `references/ui-craft/copy.md` | Voice/tone matrix, terminology, errors, empty states, CTAs. |
| `references/ui-craft/sound.md` | Web Audio, UI sound, appropriateness matrix. Rare. |
| `references/ui-craft/heuristics.md` | Nielsen's 10 + 6 design laws + 1-5 rubric. |
| `references/ui-craft/personas.md` | Player walkthroughs. |
| `references/ui-craft/state-design.md` | State lattice — idle / loading / empty / error / partial / conflict. |
| `references/ui-craft/dataviz.md` | Cleveland-McGill perceptual hierarchy, chart selection, Okabe-Ito palettes, Tufte, direct labeling. |
