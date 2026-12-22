# Personas — Walkthrough Checklists

Adapted for FiveM from [educlopez/ui-craft](https://github.com/educlopez/ui-craft), MIT, Copyright (c) 2026 Eduardo Calvo. Where it conflicts with the pack's SKILL.md, SKILL.md wins.

Three players, three journeys. A heuristic score says what's wrong in the abstract. A persona walkthrough says *who* it breaks for. Use these as overlays on top of `references/ui-craft/heuristics.md`: same UI, three different lenses.

Each persona has a checklist. Every un-ticked box is a finding. Rank findings using the same impact tags from `references/ui-craft/heuristics.md` (`blocks-task`, `adds-friction`, `reduces-trust`, `minor-polish`).

---

## 1. First-timer Ploy

**Tagline:** New to the server. Doesn't know what's possible.

**Profile:** first week in the city, reads Thai, does not know the server's jargon or keys. Opened the menu by walking into a marker.

**Journey:** Open → understand what this place does → make the first choice → get the result → close.

### Walkthrough checklist

- [ ] I understand what this screen does in 5 seconds
- [ ] No jargon I have not been taught
- [ ] One primary button is obvious
- [ ] The first choice asks for the minimum
- [ ] Empty states tell me what to do
- [ ] Terms I don't know have tooltips or inline explanations
- [ ] Messages explain the problem in plain Thai
- [ ] If I click and nothing happens, I know whether it's loading or broken
- [ ] A destructive action asks before it happens
- [ ] I know how to close it (ESC or a visible button)

### Red flags

- Title or button uses a resource name or an English code
- Empty panel with no explanation
- Icon-only buttons without tooltips
- A price is shown only after the click

---

## 2. Power User Jordan

**Tagline:** Plays 4+ hours a day. Expects to fly.

**Profile:** boss of a job or gang, opens this menu dozens of times a session, often while the city is busy around them.

**Journey:** Open → jump straight to a specific record via tab or search → do it for several entries → close.

### Walkthrough checklist

- [ ] The last tab and filter are still there on reopen
- [ ] ESC closes at once; the page never traps the mouse
- [ ] Search or filter on any list past one screen
- [ ] Buying or moving many does not take one click per unit
- [ ] Common actions answer in < 400ms
- [ ] Enter confirms where the player is typing
- [ ] Lists of 200+ rows scroll without jank
- [ ] Confirm only for what cannot be undone
- [ ] No unasked screen transitions

### Red flags

- Modal-confirm on every routine action
- Lists of 200+ items without search
- Tab resets after every server update
- Slow opening animation on a menu used all day

---

## 3. Mid-action Beam

**Tagline:** Driving, being chased, 3 seconds of attention.

**Profile:** reads the HUD or a popup while looking at the road; screen is 1280x720 and the sun is out in-game.

**Journey:** Glance → get the single answer → maybe press one key → keep playing.

### Walkthrough checklist

- [ ] The one number or line that matters is readable in a glance
- [ ] Nothing covers the middle of the game view
- [ ] Readable over a bright sky and a dark street, at 720p
- [ ] A popup never takes the mouse unless the player asked for it
- [ ] Color is not the only signal
- [ ] It goes away by itself or with one key

### Red flags

- Popup steals focus while driving
- Small grey text over a transparent background
- Pulsing animation that never stops

---

## How to Use

Run a walkthrough on the screenshots from `ui-shot`, one persona or all three.

Output format: same scorecard shape as `references/ui-craft/heuristics.md` (rows of `| Checklist item | Pass/Fail | Finding | Impact |`). End with top 3-5 findings ranked by impact tag.

Persona walkthroughs do not replace the Nielsen + Design Laws pass — they supplement it. A UI can score well on Nielsen and still fail Beam.
