# Adapt

Adapted for FiveM from [pbakaus/impeccable](https://github.com/pbakaus/impeccable), Apache-2.0. Where it conflicts with the pack's SKILL.md, SKILL.md wins.

> **Additional context needed**: target screen sizes and usage contexts.

Adapt an existing design to a different context: another screen size, aspect ratio, panel, or use case. The trap is treating adaptation as scaling. The job is rethinking the experience for the new context.

---

## Assess Adaptation Challenge

Understand what needs adaptation and why:

1. **Identify the source context**:
   - What was it designed for originally? (Full menu? Corner HUD? DUI screen in the world?)
   - What assumptions were made? (1080p? Short names? Few items?)
   - What works well in current context?

2. **Understand target context**:
   - **Screen**: 720p, 1080p, 1440p, 4K, ultrawide, 16:10, 4:3?
   - **Input method**: Mouse, keyboard only (HUD, key hints), no input at all?
   - **Surface**: Full menu, side panel, corner HUD, DUI on a prop?
   - **Usage context**: Standing at a counter, driving, in a fight, quick glance vs focused choosing?
   - **Player expectations**: What do players expect from this kind of screen?

3. **Identify adaptation challenges**:
   - What won't fit? (Content, navigation, features)
   - What won't work? (Hover with no mouse focus, thin text on a DUI seen from a distance)
   - What's inappropriate? (Full-menu patterns in a HUD, HUD patterns in a menu)

Adaptation is rethinking the experience for the new context, not scaling pixels.

## Plan Adaptation Strategy

Create context-appropriate strategy:

### Smaller or narrower screen (720p, 4:3)

- `--px` already shrinks everything; check that the smallest text is still readable and raise it if not
- Prioritize primary content (secondary content in tabs)
- Shorter text (more concise)

### Larger or wider screen (1440p, 4K, ultrawide)

- Anchor panels to the edge or centre they belong to
- Max-width constraints (don't stretch across ultrawide)
- Images large enough to stay sharp at 4K

### Full menu to HUD

- Keep only what is read at a glance; drop descriptions and secondary actions
- No hover states; show the key to press
- Calm motion, nothing that pulls the eye without reason

### Full menu to DUI (screen in the world)

- Much larger type, fewer items, higher contrast
- Read `NUI_DUI.md` for how it is drawn and clicked

## Implement Adaptations

Apply changes systematically:

### Layout Adaptation Techniques

- **CSS Grid/Flexbox**: Reflow layouts automatically
- **`calc(N * var(--px))`**: Every size follows the screen
- **`@media (aspect-ratio)`**: Different anchoring for 4:3 or ultrawide
- **Display properties**: Show/hide elements per context

### Content Adaptation

- Long lists scroll inside their own panel
- Closed pages are `display: none`

## Verify Adaptations

Test thoroughly across contexts:

- **Screen sizes**: `node ui-forge/scripts/ui-shot.mjs <html> --scenario <file> --out <folder>` covers 720p to 4K and ultrawide
- **Edge cases**: longest names, most items, no items
- **In game**: the owner tests over a real scene; name what stayed untested

When the adaptation feels native to each context, hand off to `references/impeccable/polish.md` for the final pass.
