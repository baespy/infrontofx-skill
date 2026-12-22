# Forms — System Design

Adapted for FiveM from [educlopez/ui-craft](https://github.com/educlopez/ui-craft), MIT, Copyright (c) 2026 Eduardo Calvo. Where it conflicts with the pack's SKILL.md, SKILL.md wins.

Holistic form design: timing, placement, progressive disclosure, multi-step flows, submit, keyboard contract, and field-specific patterns. Every field is validated again on the server; page checks are only for the player's comfort. Error message tone lives in `references/ui-craft/copy.md`. This file is the system that ties those tactical pieces together.

---

## When to Read This

Read when building any form longer than 2 fields, any multi-step flow, any form with conditional logic, or any destructive confirmation. A single search input doesn't need this file; a registration, settings page, or record editor does.

---

## Input Basics

One rule that belongs at the input level, before any validation or layout decision:

- **Never block paste.** Players copy plates, IDs and text.

---

## Validation Timing

The most-botched decision in form UX. Wrong timing feels punitive; right timing feels invisible.

| Trigger | When to use | When not to |
|---------|-------------|-------------|
| On blur | Format-checkable fields (amount, plate, phone number) | Required-only check — don't punish leaving a field |
| On submit | Required fields, inter-field dependencies, server-side uniqueness | Format checks that could fire earlier |
| Inline (as-you-type) | Character count, name or plate availability | Format checks (too noisy); most other fields |
| On mount | Never | Ever |

**Rules:**
- Validate on blur only after the user has interacted with the field at least once. Never validate on mount — nothing is wrong yet, and red borders on a fresh form read as hostile.
- Inline validation: debounce 300ms before showing error states. **Why:** without debounce, users see flickering error→success cycles as they type. Jittery feedback breaks the typing flow and reduces trust. 300ms is the threshold where users perceive feedback as "after I stopped" rather than "while I'm typing". (See Debounce Timings below.)
- Server-side uniqueness checks (username, slug) show a tiny spinner in the field during the check, then a green check or red error on resolve. Throttle the callback.
- On submit, surface ALL errors at once, not one at a time. Users want to fix everything in one pass.

---

## Error Placement

Where error messages live on the page. Details on copy tone are in `references/ui-craft/copy.md`.

- **Errors below the input; hints and help text ABOVE it.** Errors appear after typing, so below-field placement follows reading order. Hints are needed *while* typing; above the field they stay visible.
- **Red border on the input itself**, plus message, plus icon (`⚠` or field-specific). Color alone fails color-blind players — pair color with shape/text.
- **Scroll to first error on submit** if not in view. Focus it.
- **Summary at the top is additive, not a replacement.** For long forms, a summary box ("3 fields need attention") helps — but every field still has its own inline error.

---

## Field Layout

- **Single column.** Multi-column forms break downward momentum, create fill-order ambiguity, and people miss the second column. Exception: short, intrinsically paired fields (amount + unit) sit side by side.
- **Labels above inputs, within ~16px.** Top labels eliminate the zig-zag eye path of side labels; more distance than that and the label detaches from its field.
- **Selection widgets by option count:** 2-5 → radios or segmented control, stacked vertically (horizontal invites mis-clicks); 6-10 → radios if vertical space allows, dropdown if tight; >10 → autocomplete/type-ahead; huge taxonomies (1000+ occupations) → cascade two fields (category → item) to avoid choice paralysis. Numeric nudges → stepper with horizontal +/- and 32px targets, never a dropdown of numbers.
- **Checkbox vs toggle:** checkbox = applies on submit; toggle = applies immediately. Label checkboxes positively ("Allow automatic updates", never "Don't allow…") — test by replacing the checked box with "yes": the sentence must still make sense.
- **Submit button aligns with the fields' left edge** in stacked forms — the eye travels straight down the column and lands on it. Exception: single inline field (search, newsletter) → button attached to the field's right.
- **Never remove an error until the user changes the field.** Clearing it on re-focus without re-validation hides the problem.

---

## Progressive Disclosure

Show fields only when relevant. A form with 20 visible fields reads as homework; the same form with 6 visible and 14 revealed-on-relevance feels considerate.

- **Conditional fields appear smoothly** — use a 200ms opacity/transform transition, not a pop-in.
- **Group related fields under a shared section header** — owner details separate from vehicle details separate from payment.
- **Optional fields behind a "More options" toggle** if there are more than 2. Most users don't need them; showing them upfront adds cognitive load for no gain.
- **Never make users guess which fields are required.** Two valid schools: mark only the optional minority with "(optional)" (lighter), or mark both — asterisk on required plus "(optional)" (most explicit; favors scanners). Pick per audience and form length — but never rely on intro text ("all fields required unless noted"): users scan forms, they don't read preambles. If you use asterisks, they're black/neutral, never red — red is reserved for error states. Skip marking entirely in single-field familiar forms (amount input).
- **Field width hints at expected content length** — amount and plate narrow, full name and reason wide. Uniform full-width fields discard a free affordance.
- **Inputs sit on solid surfaces** — never semi-translucent fills over the game or imagery; legibility collapses on a bright scene.
- **Multi-step forms: max 5-7 fields per step.** **Why:** Hick's Law — decision time grows with options on-screen, and the player is mid-game.
- **Conditional reveal is one-way** until submit — don't hide a field the user has filled, even if the condition changes. Instead, disable it with a note.

---

## Multi-Step / Wizard Patterns

When a form is too long for one screen, or the steps represent logical phases (owner → vehicle → payment → confirm).

- **Progress indicator.** Numbered steps + current/total + short label per step. Not just "Step 3 of 5" — "Step 3 of 5: Payment."
- **State the cost upfront.** "3 steps, you'll need your ID card item" before step 1 — unknown length is why users abandon at step 2.
- **Order steps easy → hard.** Name and plate before payment: early wins build completion momentum; opening with the hardest ask maximizes abandonment.
- **Back button always available.** Moving back preserves all state; never re-fetch or reset.
- **Prefer an always-enabled "Next" that validates on press.** A disabled button can't say why it's disabled, gives no feedback when pressed, and is silent about why. If you do gate, the explanation must be visible inline — never tooltip-only, never silent.
- **Keep the draft in page state** between steps.
- **Resume on return.** If the player closes with ESC and reopens, restore to the last completed step, not step 1, unless the data changed.
- **Review step before final submit.** Summary of all entries grouped by section, with an "Edit" link per section that jumps back to that step and returns. Users catch their own errors cheaper than servers do.
- **Never more than ~5 steps.** See Miller's Law in `references/ui-craft/heuristics.md` — beyond 5, the user loses the map.

---

## Debounce Timings

- **Validation debounce: 300ms.** Triggers after the user pauses typing in a field. Prevents flicker; lets the user see the field's final state before judging it.

---

## Submit

The server decides every value (money, items, prices). Optimistic UI only for a page-local preference.

- **Never double-submit.** Disable the button and show busy copy (both — belt and suspenders) until the callback answers.
- **Purchases, destructive actions, high-stakes writes** — always wait for server confirmation before showing success.
- **If the server rejects,** keep the filled form and say why. Never silently revert.

---

## Keyboard Affordances

Basics most forms miss. The keyboard contract is non-negotiable on any form a user will fill more than once.

- **Enter submits from any single-line input.** Textareas get `Ctrl + Enter` for submit; plain Enter inserts a newline.
- **Tab order matches visual order.** No DOM-order surprises. Never `tabindex > 0` to hack the order — fix the DOM.
- **Submit button is focus-reachable** without `tabindex` tricks.
- **Escape closes form modals** and prompts a "Discard changes?" if the form is dirty.
- **Autofocus the first field on form open.** The Lua side must give NUI focus (`SetNuiFocus`) or typing goes to the game.

---

## Field-Specific Patterns

The fields that AI-generated forms get wrong.

| Field | Pattern |
|-------|---------|
| Phone | The in-game number format of the server's phone resource |
| Amount | `inputmode="numeric"`, whole numbers, min and max shown, never let players type the currency symbol |
| Name, plate | Length limit shown, allowed characters stated, Thai accepted where the server accepts it |
| Date | Use the format Lua sends; a small list beats a native date picker |

---

## Destructive Actions Inside Forms

Deleting characters, vehicles, gang data, or records from within a settings form.

- **Separate section** — a "Danger zone" block, visually distinct, at the bottom. Never primary-button-style for the delete action; Cancel is the primary.
- **Type-to-confirm** for irreversible deletions: require the user to type the resource name.
- Copy tone and confirmshaming rules: see `references/ui-craft/copy.md` — Banned Patterns (Dark UX).

---

## Anti-Patterns

Form sins that invalidate the rest of the work:

- **Placeholder as the only label.** Disappears on typing → user forgets what the field was.
- **Red required asterisks, or marking convention explained nowhere.** Red is the error color — a field can't be "in error" before the user touches it. Asterisks are black; the marking scheme is self-evident or legended. See Progressive Disclosure for the optional-vs-required marking decision.
- **Red validation on mount.** Nothing is wrong yet — don't punish arrival.
- **Disabled submit button with no explanation.** User can't fix what they can't see. Tooltip or inline hint explains what's missing.
- **Clearing the whole form on one error.** Preserve every valid field; only reset the invalid one.
- **"Are you sure?" after every step** in a wizard. Users desensitize and click through; save the confirm for the last, destructive moment.
- **Reset button next to submit.** Users accidentally click it. Almost never worth shipping.
- **Blocking paste** on any field — especially plates and IDs.

---

## Cross-References

- `references/ui-craft/copy.md` — voice/tone across form states, reading level, locale strings, inclusive language, error message tone, empty states, CTA discipline.
- `references/ui-craft/state-design.md` — form states (idle / submitting / success / error / partial).
- `references/ui-craft/heuristics.md` — Error Prevention heuristic, Miller's Law for step counts, Tesler's Law for progressive disclosure.
