# Impeccable

Adapted for FiveM from [pbakaus/impeccable](https://github.com/pbakaus/impeccable), Apache-2.0. Where it conflicts with the pack's SKILL.md, SKILL.md wins.

This reference gives you the tools and permission to make design that earns the name out-of-distribution craft. Work as an award-winning design director would: production-grade code, a clear POV, a deep grasp of what the client and its users need, and exceptional craft.

Core principles:
- Finish the job. No hedging, no shortcuts: the deliverable is complete, except assets the user must provide.
- Scale ambition to the surface's mode (see Modes). Most NUI pages are Operate: ambition shows as precision and restraint, and patterns the player already knows earn their place. Experience pages (reward and event screens) get full commitment: bold, distinct work with a point of view.
- Verify rendered pages at shipped sizes: `node ui-forge/scripts/ui-shot.mjs <html> --scenario <file> --out <folder>` for screenshots of every state, `node ui-forge/scripts/ui-scan.mjs <html>` for the code scan; batch fixes.
- **The brief wins.** Honor pinned aesthetics, eras, materials, fonts, and palettes even when they conflict with a saturated-pattern warning. Redirecting a clear brief toward your taste is failure.
- **Refinement preserves; redesign replaces.** Refinement keeps the incumbent identity, behavior, copy, and everything outside scope. Ask before replacing factual copy or adding claims. Redesign keeps product truth, content, function, native affordances, and constraints, but treats the old look as evidence and anti-reference; choose a replacement world in `references/impeccable/new-work.md` and write new direction lines (`references/direction.md`). Never split the difference into polish on the discarded look. Missing direction lines alone do not make a page greenfield.

## Setup

1. Read the page's direction lines (`references/direction.md`), the resource's `html/` and the Lua that opens it, once per session.
2. Load the request's playbook: its Commands-table reference for an explicit/implied command (ask once if two fit), or `references/impeccable/new-work.md` for a new page or a replacement visual world. Load split parts together: `references/impeccable/new-work-world.md` for a new or replacement world, and `references/impeccable/critique-rubric.md` for a critique. Inspect the target files first.
3. Read `references/impeccable/craft-floor.md` immediately before any UI edit, including small refinements; skip it for planning-only work.

## Modes

Choose the mode from the requested surface, not the resource, and note it in the direction lines. For deeper Operate and Read guidance, see `references/impeccable/operate.md`.

- **Operate:** the player completes a task (shop, inventory, garage, menu, dispatch, HUD); scanability, consistency, and the real usage scene lead. This is the default.
- **Experience:** the player is inside the moment (reward reveals, gacha, event and season screens); the artifact leads and chrome recedes.
- **Read:** the player understands something (rules, guide, patch notes); structure for comprehension first. Rare.
- **Persuade:** the player decides and acts (a paid offer or a season pitch). Rare in NUI.

## Commands

| Command | Playbook |
|---|---|
| `shape` | Plan UX and UI before code, then enter new-work: `references/impeccable/shape.md` |
| `extract` | Extract reusable tokens and components: `references/impeccable/extract.md` |
| `critique` | UX design review with heuristic score: `references/impeccable/critique.md` |
| `audit` | Readability, performance, and screen-size checks: `references/impeccable/audit.md` |
| `polish` | Final quality pass before shipping: `references/impeccable/polish.md` |
| `bolder` | Amplify safe or bland designs: `references/impeccable/bolder.md` |
| `quieter` | Tone down aggressive or loud designs: `references/impeccable/quieter.md` |
| `distill` | Strip to essence and remove complexity: `references/impeccable/distill.md` |
| `harden` | Edge cases, long Thai text, busy and failed states: `references/impeccable/harden.md` |
| `onboard` | First-run flows and empty states: `references/impeccable/onboard.md` |
| `animate` | Add purposeful motion: `references/impeccable/animate.md` |
| `colorize` | Add strategic color: `references/impeccable/colorize.md` |
| `typeset` | Improve typography and fonts: `references/impeccable/typeset.md` |
| `layout` | Fix spacing, rhythm, and hierarchy: `references/impeccable/layout.md` |
| `delight` | Add personality and memorable touches: `references/impeccable/delight.md` |
| `overdrive` | Push past conventional limits: `references/impeccable/overdrive.md` |
| `clarify` | Improve UX copy, labels, and error messages: `references/impeccable/clarify.md` |
| `adapt` | Adapt for screen sizes and contexts: `references/impeccable/adapt.md` |
| `optimize` | Diagnose and fix UI performance: `references/impeccable/optimize.md` |

Routing: With no command named, treat the request as general design work: a new page or a replacement world goes through `references/impeccable/new-work.md`, while narrow refinements proceed on incumbent code.
