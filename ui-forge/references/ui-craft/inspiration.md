# Patterns Observed in Mature Interfaces

Adapted for FiveM from [educlopez/ui-craft](https://github.com/educlopez/ui-craft), MIT, Copyright (c) 2026 Eduardo Calvo. Where it conflicts with the pack's SKILL.md, SKILL.md wins.

Observational pattern analysis from production-grade interfaces, abstracted from source. All values extracted from real CSS. "What Mature Interfaces Never Do" is the highest-signal section — read it first. These are calibration examples, not a house look; the page's direction decides. Pixel numbers here are artboard units at 1920x1080: write each size as `calc(N * var(--px))`.

---

## 1. Cross-Surface Patterns

Universal rules observed across the full sample. Treat as proven conventions.

| Pattern | Detail |
|---------|--------|
| **Real data and real pictures** | Never mockups or abstract graphics. Show the real item pictures, numbers and content. |
| **Tabs or interactive sections** | Areas use tabs, toggles, or live previews — never identical 3-column feature card grids. |
| **Primary plus secondary** | Primary action (solid) + secondary action (outline/ghost). "ซื้อ" + "ลองใส่" pattern. |
| **One title** | The header is a single line that says where the player is. No paragraphs. |
| **Minimal decoration** | Content IS the design. No ornamental gradients, blobs, or abstract shapes competing with the items. |
| **Every section has a distinct layout** | No two adjacent sections share the same visual structure. Variety signals intentional design. |

---

## 2. Lead Archetypes

Recurring ways to build the lead area of a screen. Each is named by structure.

### Archetype A — Minimal text-only
One large title + one line + 1-2 buttons. No visual. Relies entirely on copy. Works for confirms and short choices.

### Archetype B — Asymmetric title + item picture
Left-aligned title block, right-aligned item picture or preview. Gives a document/editorial feel.

- Layout: ~50/50 split or 40/60 text/visual
- Visual: the real item picture or the game view itself (vehicle, ped)

**When it breaks:** items with details that don't read quickly at a glance.

### Archetype C — Item-first (full-width content)
Minimal header above a large grid, map or preview. The content IS the lead.

- Header: minimal, often a single phrase or word
- Content takes 60-80% of the panel height

### Archetype D — Bento grid
A grid with mixed card sizes — one large card + 2-3 smaller. Each card shows a different thing. Communicates breadth.

### Archetype E — Editorial figure
Entries presented as numbered figures. Gives a technical publication feel.

- Each figure gets a distinct visual treatment
- No uniform card grid

---

## 3. Section Presentation Patterns

No mature interface uses identical card grids for different kinds of content.

### Tab-based sections
- Horizontal tabs or pills at the top of a section
- Each tab reveals completely different content
- Prevents the monotonous 3-column icon+heading+text grid

**When it breaks:** more than 5-6 tabs — cognitive load exceeds the benefit of the interactive reveal.

### Bento grid (varied card sizes)
- Mixed card dimensions: one large card + 2-3 smaller cards
- Each card shows a different thing
- Unequal sizing creates visual hierarchy within the grid

### Editorial figures
- Entries presented as numbered figures
- Each figure gets a distinct layout treatment
- Feels like a technical publication, not a template

### Alternating text + visual rows
- Text on one side, visual (picture/preview) on the other
- Sides alternate per row to create rhythm
- Each visual is unique — chart, item picture, stat block

### Key principle
Every section should feel designed individually for its content. If two blocks can be swapped without anyone noticing, the design is too uniform.

---

## 4. Signature Details by Pattern Type

Concrete patterns observed in production. Each stands as a reusable technique.

### Card and surface treatment
- **Grid-line border aesthetic**: horizontal and vertical borders (`border-x`, `border-y` in Tailwind) with a custom grid-border color — creates a technical grid feel without background fills
- **Inset shadow for sunken surfaces**: `box-shadow: 0 2px 6px 0 rgba(0,0,0,0.2) inset` — signals an embedded or input-like container
- **Hairline card borders**: 1px `neutral-200` with a bottom-only `rgba(0,0,0,0.04)` shadow — separation without visual weight, common in card-heavy dashboard layouts
- **Bento card sizing ratio**: ~2:1 dominant card to minor cards; never all cards equal size

### Typography signatures
- **Display italics**: italicized display headline as a typographic accent — distinctive without added color
- **Negative letter-spacing on all headings** (see Reference Token Values for exact values)
- **Font weight distribution skewed to medium**: `font-weight: 500` as the dominant weight across UI, `600` for emphasis only, `700` reserved for display scale
- **Editorial section labels**: uppercase, tracked-out, small — "FIG 0.2" or "01 / OVERVIEW" style

### Color signatures
- **One accent, used sparingly**: accent color appears in primary buttons and key interactive elements only — not in decorative elements
- **Nearly colorless base UI**: neutral-first palette; color reserved for status and brand accent
- **Dark mode via alpha overlays**: `color: rgba(255,255,255,0.9)`, `background: rgba(255,255,255,0.1)` on hover — avoids hardcoded dark-mode color values
- **Tinted neutral grays**: never pure `#000` or `#fff` as text; always cool-toned (see Reference Token Values)

### Microinteraction signatures
- **Ring-halo hover**: `box-shadow: 0 0 0 4px var(--neutral-200)` instead of background color change — reads as "glowing" selection
- **Slide-up-fade entrance**: translate Y offset + opacity fade, 50ms staggered per item, 500ms duration
- **Hover lift**: `translateY(-2px)` + shadow growth at `150-200ms ease-out`
- **No `transition: all`**: always target specific properties — `transition: box-shadow, transform, opacity`

### Spacing signatures
- **Section rhythm**: 24-48px between sections of a panel
- **Card internal padding**: 24-40px
- **Card gaps**: 24-32px
- **Header height**: 56-64px

---

## 5. What Mature Interfaces Never Do

Confirmed absent across the full observed sample:

| Anti-Pattern | Why It Fails |
|-------------|-------------|
| **Emoji icons in feature lists** | Looks unfinished. Production UIs use custom SVG icons or real pictures. |
| **Colored gradient text** | None use rainbow or multi-color gradient text. Even dark-themed interfaces avoid it. |
| **Identical 3-column feature cards** | No section repeats the same card layout for different content. Each section is bespoke. |
| **Placeholder or generic text** | Every piece of text is specific to the page. No "lorem ipsum" energy. |
| **Bouncy/elastic animations** | Motion is subtle and functional. No bounce, no wiggle, no playful easing. |
| **Colored pill badges for metrics** | Metrics are displayed as plain text with clear hierarchy, not decorated badges. |
| **ALL CAPS headings** | Sentence case or title case throughout. No uppercase headings. |
| **Glassmorphism** | Not a single frosted-glass panel. Even dark-themed interfaces avoid it. |
| **Abstract blob/orb decorations** | Intentional branded gradients exist. Generic decorative blobs do not. |
| **Multiple competing accent colors** | One accent color, used consistently and sparingly. |
| **Generic CTAs** | No "ตกลง" or "Click here." Every button is specific: "ซื้อ", "เก็บรถ", "รับเคส". |
| **Walls of text** | No section has more than 2-3 sentences. Copy is ruthlessly concise. |
| **Pure black text** | None use `#000000`. Darkest text is cool gray — `#414552` or `#18181b` (zinc-900). |

---

## 6. Reference Token Values

Values extracted from production CSS. Use as calibration for "what premium feels like in code." Where two observed systems differ significantly, both are shown with labels.

### Type scale ranges observed

```
Display (48-76px):     weight 700, line-height 1.05, letter-spacing -0.04em
Section (48-56px):  weight 700, line-height 1.1,  letter-spacing -0.03em
Card (24-32px):     weight 600, line-height 1.2,  letter-spacing -0.02em
Body (16-17px):     weight 400, line-height 1.5,  letter-spacing normal
```

**Pattern A (medium-dominant)**: `font-weight: 500` as primary UI weight (120+ instances), `600` for emphasis only, `700` avoided entirely.
**Pattern B (bold-dominant)**: `700` reserved for display and section headings only; `400` for all body copy.

### Spacing scales observed

```
Section gaps:      24-48px
Card gaps:         24-32px
Card padding:      24-40px
Header height:     56-64px
Base unit:         4px
```

### Shadow stack examples

**Blue-gray tinted shadows** (never pure black):
```css
/* Resting */ box-shadow: rgb(64 68 82 / 8%) 0px 2px 5px 0px;
/* Hover */   box-shadow: rgb(64 68 82 / 8%) 0px 2px 5px 0px, rgb(64 68 82 / 8%) 0px 3px 9px 0px;
/* Focus */   box-shadow: 0 0 0 4px rgb(1 150 237 / 36%);
```

**Ring-halo hover** (neutral, no blue tint):
```css
box-shadow: 0 0 0 4px var(--neutral-200, #e5e5e5);
/* Tailwind: hover:ring-4 hover:ring-neutral-200 */
```

**Inset sunken surface**:
```css
box-shadow: 0 2px 6px 0 rgba(0,0,0,0.2) inset;
```

### Border-radius observed

**Pattern A** (restrained):
```
Inputs: 4px | Buttons: 8px | Cards: 8-10px | Pills/badges: 999em
```

**Pattern B** (more generous):
```
Buttons: 8px (rounded-lg) | Cards: 12-16px (rounded-xl / rounded-2xl) | Badges: 9999px (rounded-full)
```

The difference teaches: card radius scales up proportionally with card size. Small cards (dashboard widgets) at 8px, large cards (showcase screen) at 12-16px.

### Color tinted-neutral examples

```
Text primary:   #414552  (cool gray-700, NOT #000)
Text secondary: #687385  (cool gray-500)
Borders:        #d5dbe1  (cool gray-150)
Surface:        #f6f8fa  (cool gray-50)
Brand accent:   #625afa  (purple-500 — one example; substitute project accent)
```

**Dark mode via alpha** (avoids hardcoded dark-mode palette):
```css
color: rgba(255,255,255,0.9);           /* Tailwind: text-white/90 */
background: rgba(255,255,255,0.1);      /* Tailwind: hover:bg-white/10 */
```

### Motion timing observed

```
Hover transitions:    150-200ms ease-out
Entrance animations:  500ms duration, 50ms staggered delay per item
Transform:            translateY(-2px) on hover lift
Property targeting:   box-shadow, transform, opacity — never transition: all
```

**Font pairing pattern** (display + system + mono):
```
Display headings: a font with character (Thai too if it carries Thai)
Body:             a quiet Thai sans from `references/direction.md`
Code/technical:   Geist Mono or equivalent monospace
```
