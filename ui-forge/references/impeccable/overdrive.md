# Overdrive

Adapted for FiveM from [pbakaus/impeccable](https://github.com/pbakaus/impeccable), Apache-2.0. Where it conflicts with the pack's SKILL.md, SKILL.md wins.

Push an interface past conventional limits. This isn't just about visual effects. It's about using the full power of the browser to make any part of an interface feel extraordinary: a list that handles thousands of items, a dialog that morphs from its trigger, a form that validates as you type, a reward reveal that feels cinematic.

Context decides what "extraordinary" means. A particle system on a season reward screen is impressive. The same particle system on a settings page is embarrassing. But a settings page with instant optimistic saves and animated state transitions? That's extraordinary too. Understand the page's personality and goals before deciding what's appropriate.

### Propose Before Building

This command has the highest potential to misfire. Do NOT jump straight into implementation. You MUST:

1. **Think through 2-3 different directions**: consider different techniques, levels of ambition, and aesthetic approaches. For each direction, briefly describe what the result would look and feel like.
2. **Get the owner's pick before writing any code.** Recommend one. Ask with the AskUserQuestion tool and wait for the answer before continuing. Carry each direction's description and its trade-offs (CEF support, performance cost, complexity) inside the option itself, so the user is choosing between things they can read. A structured question blocks the message it rides in until the user answers, so directions written alongside the question stay invisible while the user is being asked to choose between them.
3. Only proceed with the direction the user confirms.

Skipping this step risks building something embarrassing that needs to be thrown away.

### Verify in Screenshots and In Game

Ambitious effects rarely work on the first try, so verify them with `node ui-forge/scripts/ui-shot.mjs <html> --scenario <file> --out <folder>` and in the game rather than from code: an effect that technically runs can still stutter, ease wrong, or land on the wrong frame. Aim the checks at timing, easing, and smoothness, batch the fixes between looks, and keep refining until the effect is extraordinary.

---

## Assess What "Extraordinary" Means Here

The right kind of technical ambition depends entirely on what you're working with. Before choosing a technique, ask: **what would make a user of THIS specific interface say "wow, that's nice"?**

### For reward and event screens

Reveals, gacha rolls, season openers: the "wow" is often sensory: a staged reveal, a shader background, a cinematic open, art that responds to the cursor.

### For functional UI
Lists, forms, dialogs, menus: the "wow" is in how it FEELS: a dialog that morphs from the button that triggered it, a list that scrolls thousands of items smoothly via virtual scrolling, a form that validates instantly, drag-and-drop with spring physics.

### For performance-critical UI
The "wow" is invisible but felt: a search that filters thousands of items without a flicker, a complex form that never blocks the main thread, a HUD that costs nothing while idle. The interface just never hesitates.

### For data-heavy interfaces
Maps, charts and boards: the "wow" is in fluidity: GPU-accelerated rendering via Canvas/WebGL for massive datasets, animated transitions between data states, force-directed graph layouts that settle naturally.

**The common thread**: something about the implementation goes beyond what players expect from a server menu. The technique serves the experience, not the other way around.

## The Toolkit

Organized by what you're trying to achieve, not by technology name.

### Make transitions feel cinematic
- **View Transitions API** (Chromium 111+, so gate it and keep a plain fallback): shared element morphing between states. A list item expanding into a detail panel. A button morphing into a dialog. This is the closest thing to native FLIP animations.
- **`@starting-style`** (Chromium 117+, progressive only): animate elements from `display: none` to visible with CSS only, including entry keyframes
- **Spring physics**: natural motion with mass, tension, and damping instead of cubic-bezier. Libraries: motion (formerly Framer Motion), GSAP, or roll your own spring solver.

### Render beyond CSS
- **WebGL**: shader effects, post-processing, particle systems. Libraries: Three.js, OGL (lightweight), regl. Use for effects CSS can't express.
- **Canvas 2D / OffscreenCanvas**: custom rendering, pixel manipulation, or moving heavy rendering off the main thread entirely via Web Workers + OffscreenCanvas.
- **SVG filter chains**: displacement maps, turbulence, morphology for organic distortion effects. CSS-animatable.

### Make data feel alive
- **Virtual scrolling**: render only visible rows for tables/lists with tens of thousands of items. No library required for simple cases; TanStack Virtual for complex ones.
- **GPU-accelerated charts**: Canvas or WebGL-rendered maps and charts for datasets too large for SVG/DOM.
- **Animated data transitions**: morph between chart states rather than replacing. CSS transforms or the Web Animations API.

### Animate complex properties
- **`@property`** (Chromium 85+): register custom CSS properties with types, enabling animation of gradients, colors, and complex values that CSS can't normally interpolate.
- **Web Animations API**: JavaScript-driven animations with the performance of CSS. Composable, cancellable, reversible. The foundation for complex choreography.

### Push performance boundaries
- **Web Workers**: move computation off the main thread. Heavy data processing, image manipulation, search indexing: anything that would cause jank.
- **OffscreenCanvas**: render in a Worker thread. The main thread stays free while complex visuals render in the background.

### Sound

- **Web Audio API**: audio-reactive visuals, short sonic feedback. Keep it quiet under voice chat; game sounds can also be played from Lua.

**NOTE**: This command is about enhancing how an interface FEELS, not changing what a product DOES. Adding new server features, rewards, or data are product decisions, not UI enhancements. Focus on making existing features feel extraordinary.

## Implement with Discipline

### Progressive enhancement is non-negotiable

Every technique must degrade gracefully. The experience without the enhancement must still be good.

```css
@supports (animation-timeline: scroll()) {
  .list { animation-timeline: scroll(); }
}
```

```javascript
if (document.startViewTransition) { document.startViewTransition(render); }
else { render(); }
```

### Performance rules

- The game is running behind the page: keep the added frame cost small. If the frame rate visibly drops, simplify.
- Lazy-initialize heavy resources (WebGL contexts, WASM modules) only when the page opens, and release them when it closes.
- Pause off-screen rendering. Kill what you can't see; nothing runs while the page is closed.
- Test in game on a mid-range PC, not just your development machine.

### Polish is the difference

The gap between "cool" and "extraordinary" is in the last 20% of refinement: the easing curve on a spring animation, the timing offset in a staggered reveal, the subtle secondary motion that makes a transition feel physical. Don't ship the first version that works; ship the version that feels inevitable.

**NEVER**:
- Ship effects that cost players frames
- Use APIs newer than Chromium 103 without a functional fallback
- Add loud or looping sound
- Use technical ambition to mask weak design fundamentals; fix those first with other commands
- Layer multiple competing extraordinary moments. Focus creates impact, excess creates noise

## Verify the Result

- **The wow test**: Show it to someone who hasn't seen it. Do they react?
- **The removal test**: Take it away. Does the experience feel diminished, or does nobody notice?
- **The machine test**: Run it in game on a weak PC. Still smooth?
- **The context test**: Does this make sense for THIS server and this page?

"Technically extraordinary" isn't about using the newest API. It's about making an interface do something players didn't think a server menu could do.
