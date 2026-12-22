# Spec reference

## Top level

| Field | Value |
| --- | --- |
| `size` | `16:9` 1920×1080, `1:1` 1920×1920, `6:5` 2592×2160, `2:1` 2000×1000, `3:2` 2048×1365, `4:5` 1536×1920, `9:16` 1080×1920, `cover` 2000×761 or `[w,h]` |
| `layout` | `square-support` (style A), `gun-support` (style B); others `hero-right` `hero-left` `hero-center` `pack-grid` `product` exist in the engine but are not used for this skill's work |
| `theme` | `crimson`, `cobalt`, `violet`, `toxic`, `ember`, `rose`, `haunt`, `teal`, `pastel`, `ocean` |
| `accent`, `accent2` | hex colors replacing theme colors |
| `seed` | Number; changes the random effect pattern; unchanged gives the same image |
| `grain` | Film grain strength, default `.22`, `0` = off |
| `vignette` | Corner darkness, default `.55`, `0` = off |
| `shade` | Shadow behind text `left`, `right`, `bottom`, `none` |

## `background`

| Field | Value |
| --- | --- |
| `image` | Background image; if omitted, generated from theme |
| `blur`, `brightness`, `tint` | Background image adjustments; `tint` is theme color intensity |
| `shape` | `diagonal`, `triangle`, `burst`, `none` |
| `ghost`, `ghostAlpha`, `ghostX`, `ghostY`, `ghostSize` | Faint giant letters as background (style B uses `W`), `ghostAlpha` 0.2 |
| `weave` | Fine woven fabric pattern (alternating grid), `true` or 0-1 (0.32) |
| `swirl`, `swirlX`, `swirlY` | Stacked light rings behind the character, strength 0-1+, position as fraction of image (**the owner ordered it removed; set 0 or omit in Support work**) |
| `image` | Background image path (generated hazy with Gemini), used with `shape "none"`, `tint 0`, `brightness` |
| `watermark`, `wmAlpha`, `wmSize`, `wmX`, `wmY`, `wmRotate` | Faint giant logo as background (black-white, screen mode), `wmAlpha` 0.07 |
| `texture` | Diagonal woven pattern, `true` or strength 0-1 (0.32) |
| `lightX`, `lightY` | Light origin |
| `clouds` | Fog strength when there is no background image, default `1` |
| `ground`, `groundY` | `true` to add a dark road floor at the bottom |

## `fx`

`lightning`, `sparks`, `bokeh`, `bokehFront`, `arcs`, `streaks`, `spikes` are counts (`bokeh` blurred dots in the back layer at 3 depths, `bokehFront` large front blurred dots at image edges, `arcs` glowing energy lines in the back layer, set vertical range with `arcsY [top,bottom]`), `focus` is `[x,y]` effects rush toward, `flare` is `[x,y,radius]`

## `heroes` and `props`

`heroes` are ordered back to front and take default positions from the layout; `props` must specify position, used for floating items or vehicles; add `"behind": true` to place behind the character

| Field | Meaning |
| --- | --- |
| `src` | Transparent PNG |
| `x`, `y` | Horizontal center position and bottom edge position |
| `h` or `w` | Height or width relative to the image |
| `flip`, `rotate` | Mirror horizontally, rotate in degrees |
| `grade` | Theme color wash, default `.32`, `0` keeps true color |
| `rim` | Rim light, `false` or strength number |
| `glow`, `glowSize` | Glow around the body |
| `opacity`, `blur` | For a large character shadow behind |
| `soften` | Softness of cut edges, default 1, `0` = off |
| `bright`, `contrast`, `saturate` | CSS filter multipliers on the character (e.g. `bright 1.1`), for white outfits that look dull |
| `fade` | `{"bottom":.3,"left":.2}` fade from edges, for images without background removal |

## `title`

| Field | Meaning |
| --- | --- |
| `style` | `stack`, `tone`, `racing`, `gold`, `neon`, `bubble` |
| `lines` | Text or `{ "t": "...", "scale": 1, "color": "a" }` where `color` is `a`, `a2` or hex |
| `kicker`, `sub`, `note` | Text above title, letterspaced subword under title, info line |
| `script` | Signature across, Latin letters only; `scriptColor`, `scriptX`, `scriptY`, `scriptWidth` |
| `width` | Width relative to the column, default `1` |
| `justify` | `false` to make every line the same size |
| `textAlign` | Text alignment within the block |
| `behindHero` | `true` puts the text column behind the character, good for big words; check it is still readable |

## Other sections

| Field | Value |
| --- | --- |
| `column` | `{x,w,top,bottom,justify,align}` moves the text column |
| `badge`, `badgeSize` | Fading text strip, e.g. event date |
| `items` | `{style,cols,gap,w,x,y,list:[{name,qty,img}]}` where `style` is `stripe`, `chamfer`, `dark`, `glass`, `hex` |
| `panel` | `[x,y,w,h]` translucent panel behind cards (default per `gun-support` layout), `false` disables |
| `items.opacity` | **0-1** translucent frosted-glass cards in `tag` style (thin border, card background translucent per value); 0.5 = half; omitted = opaque |
| `items.cardLogo` | Logo path used as card background in `stripe` style, half visible, replacing the stripes |
| `logo` | `{src,w,corner}` where `corner` is `tl`, `tr`, `bl`, `br` |
| `footer` | `{style,size,x,y,align,socials:[{type,text}]}` where `style` is `chips`, `pill`, `slash` and `type` is `facebook`, `discord`, `tiktok` |

## Renderer messages

| Message | Fix |
| --- | --- |
| `image not found` | Check path relative to the spec file |
| `low-res subject` / `low-res item` | Ask for a larger image or tell the owner it will be soft |
| `column content is taller` | Fewer cards, change `cols` or widen `column` |
| `overflows the poster` | Shrink or move |
| `no hardware GPU` or `did not confirm a hardware GPU` | GPU unusable; check drivers or remote connection; never switch to software rendering |



## Added top-level spec keys (not in the tables above)

| Key | Meaning |
| --- | --- |
| `bloom` | {blur, bright, saturate, alpha} whole-image glow (bright blurred copy screened over), use `alpha` .2; above .25 faces burn out |
| `frontShade` | [top,bottom] fraction from the bottom edge, overrides the layout value (square-support originally [.6,.34] made the character dull), `false` = off |

