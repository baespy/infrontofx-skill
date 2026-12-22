# State Design — Design the Unhappy Path First

Adapted for FiveM from [educlopez/ui-craft](https://github.com/educlopez/ui-craft), MIT, Copyright (c) 2026 Eduardo Calvo. Where it conflicts with the pack's SKILL.md, SKILL.md wins.

Every interactive surface has more states than "it works." The happy path is the easy one. Idle, loading, empty, error, partial, conflict, and no-reply are where real UX lives — and where AI-generated UIs fall apart.

Design every state before writing any markup. Stub the ones the knob level doesn't require — don't skip them.

---

## The State Lattice

Every component-that-touches-data has this set. For each, design the visual AND the copy before coding.

The pack's state list per screen type is in `references/screens.md`; each state gets an entry in the `ui-shot` scenario.

| State | What to design | Common mistake |
|-------|---------------|----------------|
| **Idle** | Default resting state. Primary action obvious. | Treating "empty form" as idle — it's actually Empty. |
| **Loading** | Skeleton matching final layout. Appears after 200ms. | Centered spinner on a blank screen (no layout match, no cue). |
| **Empty** | Explain why empty + CTA to fix it. | "No data" with no illustration, no explanation, no next step. |
| **Error** | Specific cause + one-click recovery. | "Something went wrong" with no detail and no retry. |
| **Partial** | Some data loaded, some failing. Show what succeeded. | Hide everything because one field failed — user sees blank. |
| **Success** | Positive feedback, brief, visual + textual. | Notify that vanishes in 1s; player misses it. |
| **Conflict** | Two actors edited. Show both, let user resolve. | Last write wins silently; prior user's work is gone. |
| **No reply** | Server never answers. Release the busy button, say so, keep ESC working. | Button stays busy forever; player is stuck with the mouse. |

---

## Design the Unhappy Path First

Designing loading / empty / error states first produces a better happy path. When you start from "the list is empty and we need to onboard the user," the happy-path card has a job it has to fit into, not the other way around. When you start from "this callback returns an error," your loading skeleton and retry copy are baked in, not bolted on.

Teams that design happy-first ship demos that crumble on real data. Teams that design unhappy-first ship products.

---

## Loading States

**Skeleton rules:**
- Match the final layout — same grid, same rough box sizes. Skeletons that don't match cause cumulative layout shift (CLS) when real content arrives.
- Show after **200ms**, not immediately. A flash of skeleton for fast responses looks broken.
- Set an upper bound of **5s**. Past that, escalate to a progress indicator or a timeout message with a retry.
- Use a subtle pulse or shimmer — not a spinner on top of a skeleton. One signal is enough.
- Preserve stable layout for known elements (avatar, title) while skeletonizing variable ones (body, list).

**Button loading:**
- Keep the label; don't swap to just a spinner. Users lose context.
- Disable but don't hide — users click it trying to cancel.
- Spinner goes *inside* the button, not next to it.

**Tab loading:**
- Paint the new tab immediately; fill data into it.
- A progress bar at the top of the panel is better than a blank screen.

---

## Empty States

Empty states are the most skipped state and the most valuable. A first-time user sees an empty state before any happy path.

**Required:**
- Explain **why** it's empty — "You haven't created any projects yet" beats "No data"
- Offer **a next action** — a CTA to populate the state. Every empty state is a call to onboard.
- Visual or illustration — even a subtle icon. Prevents the "this page is broken" read.
- Secondary info if useful — "Projects help you organize your work. Learn more."

**Empty state types:**
- **First-run empty** (player owns nothing yet) — guidance. Heavy CTA.
- **Filtered empty** (user applied filters that match nothing) — "No results — try removing filters" with a clear-filters button.
- **Cleared empty** (user archived / deleted everything) — celebratory or contextual; may not need a CTA.

---

## Error States

Specific beats generic. Actionable beats dead-end. Recoverable beats fatal.

**Field-level errors:**
- Inline, at the field. Not a toast, not a global banner.
- Describe the problem AND the fix — "Password must include a number" beats "Invalid password."
- Red is a signal, not the whole message. Pair color with icon and text.

**Form-level errors:**
- Scroll to the first invalid field, focus it.
- Summary at the top is fine in addition to inline, not instead of.

**Server errors:**
- Specific cause if you know it ("เงินสดไม่พอ"), sent through the server notify.
- One-click retry where possible.
- Never blame the player for server failures.

**No-reply errors:**
- Distinguish no reply from rejected from not allowed. Different causes, different fixes.
- Keep the in-flight state — don't throw away the form the user just filled.

---

## Conflict, Partial, and No-Reply States

These are the forgotten states. Designing them separates products from demos.

### Conflict

Two users edited the same resource at the same time. Someone's about to lose work if you don't handle this.

- The server detects it (stock, money, ownership changed) and rejects.
- Send fresh data, show what changed, let the player choose again.
- Never silently overwrite. The "last write wins" pattern looks like a bug to the losing user.
- For shared screens (stash, shared menu), push updates to every viewer rather than showing conflict UI.

### Partial

Some data loaded, some failed. Common with multi-source dashboards.

- Show what succeeded.
- Mark what failed with a per-tile error state, not a page-level one.
- Let the user retry the failing piece without reloading the rest.
- Example: dashboard with 6 metrics, one metric query fails — render 5 metrics + one inline error tile with retry.

### No reply

The server does not answer, or the resource is restarting.

- Time the request out and release the busy state.
- Keep what the player typed.
- ESC and close always work, and `onResourceStop` closes the page and frees focus.
- Never queue a purchase to send later.

---

## State Machine Reference

Don't ship a state library for this. But think in state machines. Pseudocode:

```
states:
  idle          -> on FETCH -> loading
  loading       -> on SUCCESS(data=empty)   -> empty
                 -> on SUCCESS(data)         -> success
                 -> on SUCCESS(data=partial) -> partial
                 -> on NO_REPLY              -> noReply
                 -> on ERROR(server)         -> error
                 -> on TIMEOUT               -> error
  empty         -> on CREATE  -> loading
  error         -> on RETRY   -> loading
  partial       -> on RETRY   -> loading (retains successful data)
  noReply       -> on RETRY   -> loading
  success       -> on EDIT    -> loading
                 -> on CONFLICT -> conflict
  conflict      -> on RESOLVE -> loading
```

The mental model is the value. Use one `state` field on the app class, or whatever the project uses. Just don't model states as disconnected booleans (`isLoading && !error && !data`) — that's how impossible states appear.

---

## Checklist

Before any interactive surface ships, every item on this list is designed (not necessarily implemented — design can be "stubbed as an empty component"):

- [ ] Idle state has a clear primary action
- [ ] Loading state matches final layout; appears after 200ms
- [ ] Empty state has explanation + CTA + visual
- [ ] Error state is specific, actionable, and recoverable
- [ ] Partial state handled if data has multiple sources
- [ ] Success state provides visual feedback (not color-only)
- [ ] Conflict state exists if the resource is collaborative
- [ ] No-reply state exists for every server callback

**Knob gating:**

| CRAFT_LEVEL | Required states |
|-------------|----------------|
| ≤ 4 | idle, loading, error |
| 5-7 | idle, loading, empty, error, success |
| 8+ | all of the above plus partial, conflict, no-reply |

Missing a required state is a finding. Fix before declaring the happy path "done."

---

## Cross-Refs

- `references/ui-craft/heuristics.md` — visibility of system status (Nielsen #1) is the principle behind the loading/partial states; use it to argue severity.
- `references/ui-craft/forms.md` — validation timing and error-state placement for form surfaces.
- `references/screens.md` — required states per screen type.
