# New visual work

Adapted for FiveM from [pbakaus/impeccable](https://github.com/pbakaus/impeccable), Apache-2.0. Where it conflicts with the pack's SKILL.md, SKILL.md wins.

Use this flow for a new page or replacement visual identity. The resource and its Lua own product truth, and the page's direction lines (`references/direction.md`) own the visual decisions.

## 1. Decide what is already true

Read the page's direction lines, representative code, tokens, components, and assets.

- **Redesign:** preserve product truth, content, function, constraints, and explicit brand commitments; replace the old visual world rather than polishing it.
- **Established world:** inherit it. Missing direction lines never erase coherent code identity; write it down instead of inventing one.
- **Incomplete brand:** preserve confirmed assets and recognizable traits, then expand the system with the user for this surface.
- **World named in the request:** a reference, colour, logo, or mood the owner gives wins; commit to it in the direction lines.
- **No visual authority:** create a new world with the user.

A section, component, feature, or state inside an established surface inherits that surface. Never turn a local addition into a new identity exercise.

## 2. Ask what will change the work

Before implementation, ask only what the resource, Lua and request do not already answer: at most 3 questions at once, each with a recommended answer, through the structured question tool when available. For a clear task, state your reading and go on. An established look settles the visual world, not this surface's purpose or concept.

- **Persuade:** who must act, what they should believe, which real content or assets earn that belief.
- **Operate:** the task, information, important states, frequency, constraints.
- **Read:** the reader's question, source material, structure, wayfinding.
- **Experience:** what leads, how exploration unfolds, which interaction or transition matters.

Across modes, ask what success looks like, what must remain untouched, and what would make a polished result feel wrong. Never ask for CSS values or canned aesthetic lanes. On a new or replacement world these are product questions only: propose no look of your own before the candidate list exists, because a direction named in a question is the one the answer confirms.

## 3. Choose the right amount of invention

### Extend an existing surface

Inherit its world and composition. Resolve only the new purpose, content, hierarchy, states, interaction, and how the addition joins the surrounding experience. No concept tournament, and no change to the direction lines unless the user approves a durable system change.

### Create a whole surface inside an established world

Keep the visual system fixed. Derive five to seven materially different structures from the content, task, and user behavior, ordered by resonance. A whole new page, screen, or flow is open unless the person's own words fix its layout; the kind of content (a price list, a list of jobs, a form) never settles it. Pick the strongest structure. For a big page, or when two structures are close, show the two as one line plus one screenshot of the main state each, and recommend one. Skip this for local extensions or narrow, specified requests.

### Create or replace the visual world

Read `references/impeccable/new-work-world.md`, follow it, and return for step 4 once a direction is locked.

## 4. Commit the world

Pick a color strategy before picking colors: Restrained (neutrals tinted from the world plus one accent; common on screens people operate or read, where the mode's rules still ask colour to do real jobs), Committed (one saturated color carries 30-60% of the surface), Full palette (3-4 named roles), or Drenched (the surface IS the color). Persuade and Experience surfaces have permission for the bolder strategies; take them when the brief allows. Color commits at page scale: fields that own whole regions, not accents scattered over a neutral ground. Dark or light is never a default: write one sentence of physical scene (who uses this, where in the game, at night or at noon) and let it force the answer.

Choose faces like objects from the subject's world, in the mode's register. Operate and Read surfaces are well served by workhorse UI faces; Persuade and Experience surfaces want faces with a point of view, and these training-data defaults mean you stopped looking: Fraunces, Playfair Display, Cormorant, Lora, Crimson, Newsreader, Syne, Space Grotesk, Space Mono, IBM Plex, Inter-as-display, DM Sans, DM Serif, Outfit, Plus Jakarta Sans, Instrument Sans. Naming one of these faces anyway requires a reason no other face could satisfy, and a subject association is never that reason: books wanting a serif, bookshops wanting hand-lettering, and tech wanting a mono are the associations the list exists to break. Fonts are local files (`node ui-forge/scripts/get-font.mjs`, Thai families in `references/direction.md`), and Thai text needs a face with Thai.

Calibration: AI-generated interfaces cluster around a few looks regardless of subject: warm cream ground, high-contrast serif display, and a terracotta or signal-red accent; near-black with one neon accent and glowing edges; broadsheet-editorial hairlines, italic display serif, and small tracked mono labels; flat saturated ink with black boxes, hard offset shadows, and heavy condensed display type. All are legitimate when the brief calls for them. Where the brief leaves the aesthetic free, landing in one means the self-check failed: if someone could guess your aesthetic from the category alone, or from category-plus-avoidance, rework until neither answer is obvious. Energy is not the enemy of trust: a brief's negative constraints (no gamification, no hype) rule out those devices, not exuberance, and adjectives describing the product's behavior (quiet support, calm coaching) do not dictate the surface's energy. A bookish, warm, or child-facing subject does not soften the calibration: book cloth, thread, jackets, endpapers, and shelf ephemera span the whole saturated spectrum, and cream paper is the smallest corner of that world; landing on cream plus serif for a book subject is the default wearing the subject's clothes. A brief-pinned world pins the world, not its softest rendition: the pinned world's full material range stays in play, and a rendition matching what any model ships for that world failed the self-check at execution rather than selection.

Your measured rendition prior: warm, bookish, family, and child-facing subjects come out as cream grounds, serif display with italic accents, and lamplight, even when the assigned direction never asked for them. Treat that first palette as already spent. Before writing code, reread your direction lines: when it says cream, paper, parchment, ivory, or lamplight for a Persuade surface the brief did not pin, the rendition failed and you rework it from the world's saturated materials first. The same subject renders as bookcloth, thread, jacket, and endpaper color on other models; nothing about the subject requires your default.

## 5. Record the decision

Before writing code, write the direction lines from `references/direction.md`:

- **Page / Vibe / From the real world:** the one idea this page owns and the category default it refuses.
- **Colour / Type / Shape:** the palette and component language, recognizable with content removed.
- **Layout:** exact composition, scale, and primary action placement.
- **Motion / Signature:** how it opens, how a click feels, and the one detail people remember.

If any line reads like a mood, the direction is not decided yet. Never copy the direction into the produced HTML, CSS, or JS; it goes in the report.

## 6. Build with full commitment

Build the assigned direction, not a safer interpretation of it. The form supplies structure, reading order, component conventions, and native motion; the resource and Lua supply every fact. Commit every atom: nav, buttons, inputs, and links are rebuilt in the form's vocabulary, and a stock component inside a committed form is a lapse. Land the first build fully committed; the passes that follow exist to make the committed thing clear and effective, never to dilute it. In unattended work, the safe rendition is the known risk.

### Building

- **The first viewport is a thesis, not a header.** Demonstrate the mechanism immediately, at the scale the form has in life; do not trap the concept inside a standard card shell. The memory test: if someone closed the page after one look, what would they describe an hour later? If the honest answer is a mood, the concept has not committed yet.
- **Prove, don't claim.** Show the subject doing its job: the interface at work, the mechanism dramatized, specifics a competitor could not copy-paste. Demonstration data is design material: author it at full fidelity in the ui-shot scenario file; labels, prices, and stock in the page come from Lua, and claims stay uninventable.
- **Author the assets; never substitute chrome.** Great surfaces live on carefully made content: names, entries, copy, covers, thumbnails, textures. In greenfield work every blank the ask round left open is yours to author at production fidelity; content is authorable, no state is omittable. Gradients, glass, generic icon tiles, and many-vertex `clip-path` polygons where an authored asset belongs are the gap wearing chrome.
- **Draw a print material in its own technique.** A world whose illustration is engraved, etched, or pen-and-ink is drawn as line: strokes carry the form, hatching (SVG patterns clipped to each shape) carries the tone, and colour sits inside the lines as a translucent wash. Flat fills under a thin outline read as clip-art, which the finish reviewer sends back for a rebuild. Use the world's own assets or one drawn subject per plate; never write a drawing engine.
- **Build the form's web leverage.** When the chosen world names a technique (canvas, WebGL, generative motion), build the technique itself, not a static imitation of it, within what Chromium 103 and the game's frame budget allow.
- **Pace the screen like a studio.** Vary density, scale, image, motion, and quiet inside one grammar; a dense region earns a quiet one. One spacing rhythm throughout, with more space above a heading than below it.
- **Use real imagery when the brief implies it.** Prefer the server's own item and vehicle pictures; one decisive image beats five mediocre ones. Every file is local and listed in `files`, never a remote URL.
- **Author motion as material.** Give the page the form's native motion once, orchestrated, rather than scattered hover effects. Bound expensive effects and keep content visible by default.

Preserve semantics, readability, performance, scaling, the NUI contract (`action` names, data shape, callbacks), project conventions, and working behavior.

## 7. Inspect and finish

### Capture and self-check

Run `node ui-forge/scripts/ui-scan.mjs <html>` and fix what it reports, then `node ui-forge/scripts/ui-shot.mjs <html> --scenario <file> --out <folder>` with one scenario entry per reachable state (open, closed, hover, busy, failed, empty, overlong) and check the sheets for overlap and clipping at bright, dark, 720p, 1440p, 4K and ultrawide. Open every sheet to catch blank, wrong, or half-loaded regions. Walk the direction lines over the captures: every action works, code-drawn subjects read at shipped size, and the price, amount, and primary action are found in seconds. Batch material fixes and confirm once, at most 4 rounds.

### Documentation and close

Back up an existing resource to `_backup/<YYYY-MM-DD>/<resource>` before the first edit and note the work in `PROGRESS.md`. Open the final response with one line stating what is ready or what remains, then the direction, what was seen in the screenshots, and what still needs an in-game test, without softening open findings.
