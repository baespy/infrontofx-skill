# Craft floor

Adapted for FiveM from [pbakaus/impeccable](https://github.com/pbakaus/impeccable), Apache-2.0. Where it conflicts with the pack's SKILL.md, SKILL.md wins.

Load this after direction is settled; build without announcing it. A pinned brief or committed visual world overrides anything here except a ban. Act on the findings of `node ui-forge/scripts/ui-scan.mjs <html>` instead of re-auditing them by hand.

## Verify

Check these together in each batched look at the render (`node ui-forge/scripts/ui-shot.mjs <html> --scenario <file> --out <folder>`). When the page cannot run, check current tokens, CSS, components, and assets against each other.

- **Contrast:** body/placeholder ≥4.5:1, large text ≥3:1. On colored surfaces, tint secondary text from that hue or foreground; never gray. Check over both a bright and a dark game scene.
- **Depth:** shadows carry an offset and soft blur; zero-offset colored halos are decoration.
- **Spacing:** tight groups, generous separation, more space above a heading than below it. Check computed values.
- **Type:** body measure 65-75ch, display max `calc(96 * var(--px))`, tracking floor -0.04em (none on Thai), Thai line height 1.35 or more, balanced headings, clear scale/weight steps. Test real and longest Thai copy at every shot size and fix overflow.
- **Motion:** one authored moment, not scattered effects or identical section fades. Exponential ease-out from a visible default. Reach past transform/opacity: clip-path, mask, shadow, and small blurs belong when smooth; never `backdrop-filter` on a full-screen wrapper (`skills/ui/foundation.md`).
- **States:** hover, disabled, loading, error, empty, plus real content, working controls, `--px` scaling, keyboard focus where the page uses the keyboard.
- **Browser surfaces:** theme text selection, caret, scrollbars, focus rings, underline offset, and tabular numerals from the palette instead of shipping browser defaults.
- **Copy:** the product's own language; controls name their action; errors name problem and recovery. Ask before replacing factual copy or adding claims.
- **Coverage:** every brief requirement present and findable within seconds.

## Refuse

Category defaults, not bans (except where marked ban): the brief can earn them; unchosen, rewrite the element.

Page scaffolds:

- Same-size icon+heading+text card grids as page structure; nested cards are always wrong.
- Hero-metric template: big number, small label, supporting stats, accent.
- Kicker or eyebrow above a heading (ban: no brief earns it back; delete the label).
- Section numbers (01 / 02 / 03) unless sequence carries needed information.
- Modals for tasks needing neither interruption nor protected focus.

Surface habits:

- Gradient text (use weight or size).
- Glass and blur as decoration rather than a specific effect.
- A bar down one side of a rounded box (one-sided border, inset shadow, or pseudo-element), any color or state. Use a full border, tint, or leading icon/label.
- Hard offset shadows (`box-shadow: 4px 4px 0`) outside a genuinely neobrutalist world.
- Sparklines, progress rings, and soft-shadowed rounded rectangles standing in for content.
- Monospace as a "technical" costume rather than for code, data, or measurement.
- System display faces (Impact, Arial Black, platform sans) as an own-world display voice. Fetch and ship a matching face (`node ui-forge/scripts/get-font.mjs`); closest installed font is a failure.
- Unicode glyphs or emoji standing in for icons. Draw icons from a real library or authored SVG in one consistent stroke and weight.
- Geometric masks (circle, polygon, radial-gradient cutout) approximating an organic photographic contour; derive an alpha matte or produce a cut-out asset.
- Loaded symbols as ornament (ban): emblems tied to militarism, supremacy, or hate movements (e.g. Rising Sun rays, Confederate battle flag, Nazi-era insignia or stylised variants); reach for neutral forms instead. Factual documentation stays as is.
- Light or dark picked by category instead of the physical use scene (who, where, ambient light).

The floor holds mechanics, not direction. With every check green, spend the page on the committed world; when torn between refined and committed, commit.
