# Craft Intent — Read, Variance, Signature

Adapted for FiveM from [educlopez/ui-craft](https://github.com/educlopez/ui-craft), MIT, Copyright (c) 2026 Eduardo Calvo. Where it conflicts with the pack's SKILL.md, SKILL.md wins.

Load in build mode, and when the user asks for a full screen. This file is the **generative front door** — declare intent before writing code.

---

## 1. Craft Read (mandatory before code)

Before tokens or layout, output **one line** the user can react to:

> **Craft Read:** *[surface kind] for [audience], [product | showcase] language, [theme/accent hint], variance [N], signature bet: [choice].*

**Infer from:** screen kind, what the resource does, vibe words ("minimal", "editorial", "dense", "playful"), references the user named, existing brand tokens, audience.

**Examples:**

- *Craft Read: boss menu for a police chief, product language, radio-console greys + amber, variance 4, signature bet: duty roster with a live status strip.*
- *Craft Read: convenience store for players in a hurry, product language, receipt paper + red ink, variance 6, signature bet: the cart prints as a receipt.*
- *Craft Read: gacha for event night, showcase language, carnival ticket colours, variance 8, signature bet: the prize ticket tears off.*

If the brief is ambiguous, ask **one** clarifying question — never a questionnaire. If inferable, declare the Craft Read and proceed.

**Anti-default discipline:** Generated design without a committed read clusters into three defaults — (1) warm cream background (~`#F4F1EA`) + serif display + terracotta/brass accent; (2) near-black background + one bright acid-green or vermilion accent; (3) broadsheet layout — hairline rules, zero border-radius, dense columns. Each is legitimate only *when the brief asks for it*, never as a default answer to "no brand direction" — same goes for purple mesh gradients, symmetric three-icon-card heroes, full-black sidebars, and Inter-on-everything without a reason.

**Second-order check (showcase screens):** name the aesthetic lane before building ("printed ticket", "radio console", "market stall"), then ask if someone could guess it from the domain alone — "police → dark blue" is the first reflex, "police that's not-blue → black terminal" is the same reflex one tier deeper. If the lane, or any default above, is guessable from the category, rework it until it isn't — the page's specifics should pick the lane, not the category. Self-test: "would a similar brief for a *different* page on this server produce this same plan?" If yes for any axis, that's a reflex, not a decision — revise it and state what changed.

---

## 2. DESIGN_VARIANCE knob (1–10)

Separate from **VISUAL_DENSITY** (how much fits) and **CRAFT_LEVEL** (how refined). Variance controls **layout risk and creative amplitude**.

| Variance | Working menus | Showcase screens |
|----------|------------------|-------------------|
| **1–3** | Symmetric grids, safe hierarchy | Centered lead OK only with asymmetric support |
| **4–6** | Split layouts, metric hierarchy, one layout break | Split/bento panels, alternating rows |
| **7–8** | Strong typographic moments in shell (empty state, header) | Asymmetric offsets, display scale drama |
| **9–10** | Rare — one experimental shell moment only | Kinetic type, staged choreography — **explicit brief or user asks "experimental"** |

**Defaults when user doesn't specify:**

| Surface | Default variance |
|---------|------------------|
| Admin, boss menu, settings, tables | **4** |
| Shop, garage, inventory | **6** |
| Gacha, reward, event | **8** |

"Bolder" raises variance (+1–2, cap 10) and motion (+1, cap 10). "Quieter" lowers both.

---

## 3. Signature bet (mandatory — not polish-gated)

Every new page ships **exactly one** memorable decision, chosen at plan time and built in the first pass — not deferred to polish.

### Working menus (pick one)

1. Custom empty-state motif (simple SVG tied to domain)
2. Distinctive nav active indicator (left bar, pill, or dot) — system-wide
3. Header panel that shows the player's own state (job, money, plate)
4. Primary table row hover (subtle lift + shadow on the main table only)
5. Keyboard hint (`E`, `ESC`) when actions warrant it

### Showcase screens (pick one)

1. Lead picture cut mid-element at the panel edge
2. Floating card over the item (price, rarity)
3. Custom section marker (domain icon motif)
4. Distinctive button copy — specific verb, not "ตกลง"
5. One entrance moment — restrained headline or prize reveal (variance ≥7)

Name the bet in the Craft Read. Build it in the first pass.

---

## 4. Working menu patterns (admin, boss, shop, settings)

Apply on any menu the player works in — load with `references/ui-craft/dashboard.md` for stats and tables.

**Shell:** Tinted sidebar (not full black). Active nav = accent/10 + accent text. Page header row: title + context + primary action aligned.

**Data:** One hero metric (larger, accent tint); secondaries neutral. Sparklines in KPI cards where trends matter. Table rows with context (avatar, status dot, proportion bar) — not plain grids. Ghost buttons in filter toolbars; primary CTA lives outside the toolbar.

**Type & color:** `tabular-nums` on numbers. Sentence case on nav and headers. Tinted surfaces (`accent/5` on primary card). Semantic green/red only when the domain expects it.

**Motion:** Optimistic UI where saves matter. Skeletons match final layout. `:active` micro-push (`scale(0.98)`). One staggered entrance per section max, `once: true`.

**States:** Empty states with icon + one sentence + CTA. Errors with retry/copy path. Guide checklists 3–5 steps, dismissible.

**Avoid in working menus:** kinetic body copy, mesh backgrounds behind tables, glass on dense forms, decorative carousels.

---

## 5. Showcase screen patterns (gacha, event, reward)

Apply with `references/ui-craft/inspiration.md`.

**Composition:** Pick one lead archetype (item-forward, message-forward, bento, editorial figure). **No two adjacent sections share the same layout.**

**Type:** Large display title, sentence case. Font pairing from the direction — body + optional display, both with Thai when they carry Thai. Emphasize with bold **same family**, not random serif injection.

**Color:** Pick a commitment strategy first (`references/ui-craft/color.md` Commitment Axis — restrained / committed / full palette / drenched, gated by variance); default restrained: 90% neutral + one accent. No default warm-beige + brass "premium" palette unless the brief names it.

**Imagery:** showcase screens are visual, not text-only — use the real item pictures, local files.

**Motion:** Stagger 50–80ms; multi-property hover on **one** featured block. No bounce or idle float. Every animation must answer "what does this communicate?" in one sentence (hierarchy, sequence, feedback, state change) — "it looked cool" fails.

---

## 6. Rotation (when no brand direction)

Rotate **one axis per build** so outputs don't converge (the direction lines still decide; these are examples):

| Axis | Pool (pick 1) |
|------|----------------|
| Theme preset | Graphite, Porcelain, Signal, Carbon — `references/ui-craft/themes.md` |
| Accent family | indigo, teal, rose, amber, forest (OKLCH-safe) |
| Signature bet | from §3 lists |

Declare the axis in the Craft Read so the user can say "warmer accent" on iteration.

**Premium briefs must rotate palette families** — the default warm-beige + brass + espresso "premium" look is a convergence tell the moment the brief doesn't name those colors. Full family list and the never-twice-in-a-row rule: `references/ui-craft/themes.md` Premium palette families.

---

## Cross-refs

`references/ui-craft/inspiration.md` · `references/ui-craft/themes.md` · `references/ui-craft/dashboard.md` · `references/ui-craft/review.md`
