# Component Contracts

Adapted for FiveM from [educlopez/ui-craft](https://github.com/educlopez/ui-craft), MIT, Copyright (c) 2026 Eduardo Calvo. Where it conflicts with the pack's SKILL.md, SKILL.md wins.

Anatomy-level rules for the workhorse components: buttons, menus, modals, search, cards, nav. Screen-level composition lives in `references/screens.md`; form fields live in `references/ui-craft/forms.md`; metric cards and tables in `references/ui-craft/dashboard.md`. This file is the layer below: what makes an individual component read as designed. Pixel numbers here are artboard units at 1920x1080: write each size as `calc(N * var(--px))`.

---

## Buttons

**Anatomy:**

- Horizontal padding ≈ 2× vertical padding. Floors: 16px horizontal, 10px vertical. Equal padding on all sides makes a button read as a tile, not an action.
- Heights: 32-44px on the artboard. **Why:** a mouse hits a 32px target reliably. There is no touch in NUI.
- Label 14-17px. Check the height/font pair for clean vertical centering: a 32px button with 17px text can't center on whole pixels — pick value pairs whose difference is even, or the label sits visibly off-center.
- Inline groups order left→right by importance, and every state (default, hover, pressed, loading, disabled) is distinguishable without being a costume change — one property shift per state transition is usually enough.

**Icon placement carries meaning:**

- Icon **left** of label = aids scanning, communicates the action type at a glance (add, edit, download).
- Icon **right** of label = consequence or destination ("Log out →", "Continue →", external-link marker).
- Don't decorate with an icon that repeats the label without adding either.

**Depth:** flat or one subtle shadow pair (`references/ui-craft/layout.md`). Gradient fills and inner shadows on buttons are expressive opt-ins for showcase screens — inside the product they read as 2015. Anti-slop rules apply.

**Tiers and their contracts:**

- One primary per context — two solid CTAs in one view is a tie, and ties stall. Secondary = outline at ≥3:1 contrast (a light-gray outline button is indistinguishable from disabled). Tertiary = text + underline — the underline is what color-blind players recognise, not decoration.
- **Avoid disabled buttons.** They can't explain themselves and give nothing on press. Alternatives, in order: keep enabled and validate on press with errors; remove the action and say why; lock icon + explanation on press. If one survives anyway (busy, not enough money), pair it with visible inline text saying what unlocks it.
- Icon weight matches text weight, icon size matches text size; if an icon overpowers its label, fix it with a lighter stroke, not a washed-out color.

**Destructive actions — friction proportional to blast radius:**

- Low (recoverable, undo exists): act immediately + undo toast. Friction here is rude.
- Medium (recoverable with effort): confirmation dialog with verb buttons + the affected items named and highlighted.
- High (irreversible, shared, or bulk): confirmation + explicit acknowledgment — type the resource name or tick a checkbox before the destructive button activates. A misclick must not be able to complete the flow.
- Destructive buttons get LOW visual prominence (tertiary/outline) in the normal UI — prominence belongs to the actions you want repeated. Inside the confirm dialog the destructive verb is the filled one, in the danger color.

## Text Links

- **The link affordance is exclusive.** Underline + link color mean "this navigates" — nothing else gets that costume. A colored, underlined heading that isn't a link is a broken promise; an icon styled like a button that does nothing is the same lie. Decoration must never impersonate function.
- Inline links inside body text need the underline (color alone fails color-blind users); standalone links in chrome (nav, footers) may drop it when context already signals interactivity.

## Icon Labels

- **Prefer a visible text label next to icons.** Only universally-learned glyphs survive alone (search, close, play); everything else is a guess that costs a click to verify. Icon-only buttons require a tooltip as the floor — but visible labels beat it.

## Menus & Dropdowns

- **≤5 options: don't use a dropdown.** Radios or a visible segmented control — one less click, options scannable without interaction. The dropdown earns its collapse only past ~5 (6-10 still favors radios when vertical space allows; >10 wants type-ahead — full selection ladder in `references/ui-craft/forms.md` Field Layout).
- **Long lists get a scroll container with an affordance:** visible scrollbar plus the last visible item partially cut by the container edge or faded. A list that ends exactly at the container edge looks complete — users never scroll. Cutting an item mid-row is the strongest "there's more" signal available.
- **Very long lists (countries, currencies, assignees) escalate to a searchable sheet/popover** — type-ahead beats scrolling past ~20 items.
- Multi-select: each selected option visibly marked in the list + a one-step "clear all". Nested options: signal children before expansion (chevron, count).
- Power-user menus show keyboard shortcuts inline, right-aligned, in muted mono.
- On low-contrast minimal surfaces, an open menu needs a hairline stroke and/or shadow pair to separate from the page — whitespace alone can't establish the overlay plane.

## Modals

- **A modal is for decisions that interrupt for good reason** — destructive confirmations, flows that must not lose context. Minor errors and notices stay inline. If putting a task in a modal adds steps versus doing it in-flow, it doesn't belong in a modal.
- **Three ways out, always:** visible close button, an explicit cancel action, and overlay click (ESC too: it closes the dialog first, then the page).
- **Confirmation buttons are verbs, never Yes/No.** "Delete project" / "Cancel" — the button restates the consequence. Yes/No forces re-reading the question, and a negatively-phrased question ("Don't you want to keep…?") plus Yes/No produces wrong clicks under time pressure.
- Multi-step flows inside a modal show progress (step count). If the flow grows past ~3 steps, question the modal — promote to a screen.

## Search

- Input ≥32px tall with a defined boundary (border or fill) — a search field users can't find is a navigation failure.
- Placeholder shows example queries or the dominant content type ("ค้นหาชื่อไอเทม…"), not the word "ค้นหา" the icon already says.
- Type-ahead suggestions as the user types; recent searches with individual remove + clear-all when the menu is revisit-heavy.
- **The no-results state is a fork, not a wall:** show spelling-adjacent alternatives, popular queries, or a scoped-search escape ("search every category instead"). A bare "no results found" ends the task — design it like any other empty state (`references/ui-craft/state-design.md`).

## Cards (content cards)

Metric cards have their own contract in `references/ui-craft/dashboard.md`. For content/preview cards in grids:

- **Variable-length content must not break grid rhythm.** Either clamp text (line-clamp + optional tooltip for the full string) or set a shared min-height per row. Mixed card heights in one grid read as unfinished.
- Identical image aspect ratio across every card in the grid — one off-ratio image breaks the set.
- Card CTA at the bottom (the reading endpoint), with hover + active states.
- Internal padding 16-24px; grid gap 16-40px scaled by [VISUAL_DENSITY]. Multi-column grids want short content; a single-column list tolerates longer.

## Navigation (top bar)

- The server or job mark sits top-left and returns to the first tab.
- Active tab visibly marked; hover states on every item.
- One CTA in the nav, visually distinct from both the plain tabs and the screen's own primary CTA — three levels that must not tie.
- **A fixed header needs a plane separator once content scrolls under it:** 1px hairline at low contrast or an opaque fill. Without it the header and content occupy the same visual plane and collide.
- **See-through headers must be contrast-checked against what scrolls under them** and against a bright game scene.
- Overflow: collapse low-priority tabs into a "More" menu; never shrink the type to fit.

---

## Cross-Refs

`references/ui-craft/forms.md` inputs and validation · `references/ui-craft/dashboard.md` metric cards, tables, toolbars · `references/ui-craft/state-design.md` empty/error states · `references/ui-craft/motion.md` state-transition timing
