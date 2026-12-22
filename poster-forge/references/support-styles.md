# Support styles

This skill makes square 1:1 Support / Welfare posters, **one tier = one poster** (one each for Gang / Family / Newbie; all of a tier's items on one poster), in only two styles. Never offer or make other styles (no gacha, ranking, mascot, banner). Actually rendered target images are in `references/targets/`

| Style | Use when | template | Target |
| --- | --- | --- | --- |
| **A. Big dark film character face** (`face`) | All tiers, character looking at camera | `templates/support-face.json` (13 items), `templates/support-dense.json` (26 items) | `targets/face-target.jpg` |
| **B. Gun thrust at camera** (`gun`) | Gang tier / action | `templates/support-gun.json` | `targets/gun-target.jpg` |

Examples from other servers are for shape only; never use their names, logos, items or characters (`targets/ref-*.jpg`). EXTREME's own old posters in the posterphoto folder (SUPPORT GANG / NEWBIE / FAMILY, red theme, suits, glowing angular frames) are a direction the owner likes and may be used as style reference

## Style A: big dark film face

- Character on the left, very large, head near the top edge, torso fading into shadow under the cards. `heroes[0]`: `x 0.30, y 1.0-1.1, h 0.95-1.08, grade 0.12-0.2, rim 1, fade.bottom 0.3`
- Title `stack` center-right (`column x .66 w .30`) with the `Extreme` signature across it and `WELFARE` below
- Cards center-bottom, small footer at the very bottom center, the job owner's logo top right

## Style B: gun thrust at camera

- Character on the right thrusting a big gun at the camera; background has faint giant lettering (`background.ghost`) and a woven fabric pattern (`texture`)
- Title center-left, cards in a translucent panel bottom left, layout `gun-support`. The pose must come from the generated image (prompt in `image-prompts.md` recipe 1). The gun must be a custom design with no logo

## Standard look (owner-approved, do not change on your own)

**Cards** `items.style: "tag"`
- **Angular cut-corner** frame (bottom-right and top-left corners cut) with gradient border. The owner tried rounded and said it was too round; never go back to rounded
- Icon on top, **name and quantity on the same line**, name left, quantity chip right (chip with the same cut corners)
- Russo One font, readable, **same size on every card**: the engine uses the size that just fits the longest name; never some big and some small
- No rectangular frame panel behind the cards (`panel: false`), cards not oversized
- `items.cardLogo: "logo.png"` puts the job owner's logo as card background, half visible

**Card grid sizes**

| Count | `cols` | `aspect` | `w` / `x` | `band` | `gap` |
| --- | --- | --- | --- | --- | --- |
| 1-15 | 5 | default .74 | .64 / .18 | [.60,.905] (omit `y` to center in the band) | .02 |
| 16-28 | 7 | **.58** | .9 / .05 | [.585,.905] + **`y .618`** | .011 |

Tested with 26 items at `cols 7, aspect .58`, text readable. Above 28, ask the owner before splitting posters

**Spacing between cards and footer (owner complained it was too tight):** set `footer.y .968` and end the bottom card row around .90-.92, at least 60 px from the footer at 1920. If `items.y` is set the engine ignores `band`; choose one

**Owner-confirmed direction "เอาแบบนี้" (like this) (sample references GANG / GANG LADY / FAMILY SUPPORT in posterphoto, files 565705914, 566236295, 567700304).** The previous round made a vivid hazy background, and the owner sent these images saying "อยากได้แบบพวกนี้" (want ones like these). Traits: big face filling the frame, one dark color tone across the whole image, background X shape of torn-paper strips with halftone grain, diagonal spotlight from the upper left, lens flare in front, heavy film grain, title on the right with a big grey word overlapped by white handwriting, followed by white text, card group center-bottom on a dark translucent panel. Standard values are in both templates
- **Background:** generate per tier with Gemini (`agy-gen.ps1`, "X-slab" prompt in `character-prompts.md`), save as `work\ai2\bg3_<color>.png`, set `background.image`, `shape "none"`, `tint 0`, `brightness 1`, `darken 0` and **turn off** `grid 0, graffiti 0, texture 0, wmAlpha 0` (the samples have none of these; they clutter the X area)
- **Character = a "medium close-up" image Gemini generates from the owner's image:** head from hair/ornament top to chin about 45% of image height, torso continuing to the bottom edge (no green floor left below). Too tight a close-up pushes the face down behind the card panel; too wide (head to thighs) makes the face small. Crop horizontally tight to the body (`bbox`), then `upscale.ps1 -Scale 1.85`, set `heroes[0] {x .36-.37, y 1.0, h .96, fade.bottom 0}`
- **Character color:** `grade .3` (tier color wash), `saturate .85`, `contrast 1.06`, `rim .6`, `glowSize 6`
- **Light/effects:** `fx` almost all off (`sparks 14` dust only, `beams/leaks/bokeh/bokehFront/lightning/arcs 0`); use the light and sparkle baked into the background. `vignette .5`, `bloom.alpha .1`, `grain .18` and **`grainTop .2`** (film grain over everything including title and cards, like the samples). **Never use `swirl`**
- **Title:** `column {x .70, w .26, top .22, bottom .56}` `title.lines[0] {t, color "#d9cfd2"-ish light grey mixed with tier color}` `title.scriptColor "#ffffff"` `sub "WELFARE"`
- **Panel and cards:** `panel [x,y,w,h]` dark translucent panel behind cards (26 items `[.04,.575,.92,.375]` + `items.y .618`; 13 items `cols 5, x .18, w .64, band [.6,.905], panel [.14,.585,.72,.36]` center-bottom like the sample). `items.opacity .55` (translucent cards; the owner once said "ทึบ" (opaque), never go back to opaque)
- **`frontShade [.14,0]`** bottom edge only so the white footer reads on a white shirt; never raise it into a black band (the owner has complained about a black band at the bottom)
- The character must fill to the bottom edge, never fading out at the chest (owner complained "เสื้อขาด", clothes cut off)
- Every card has 3 small diagonal ticks at its top right corner

**Tier colors:** Gang red `crimson` (+`accent2 #ff7a3a`), Family purple `violet` (+`#ff8ad2`), Newbie blue `cobalt` (+`#36d6ff`)

**Language:** item names all in English; convert Thai names yourself (เงินสด = CASH, เงินแดง = RED MONEY) and tell the owner how you converted; no Thai may leak onto a card

**Footer:** `footer.size 10` small, `footer.y .968` away from cards, Facebook icon `#1877F2` and Discord `#5865F2`, white text

**Logo:** `logo {src, w .11, corner "tr"}` top right

## Character: must be a FiveM face

The owner wants characters from their server's FiveM / GTA V game, not an idol-pretty face, anime or cute child 3D render

Order of character sources:
1. **FiveM screenshot from the owner** (real player character) → regenerate with Codex from it, keeping face, hairstyle, glasses, tattoos, changing pose and outfit pattern as ordered, green background, then `cutout.ps1 -Chroma` (see prompts in `character-prompts.md` and SKILL.md)
2. **3D images on white from the owner** (couple image, black shirt on white) → cut with `cutout.ps1 -NoCrop`, then `isolate.ps1` to separate each person, `erase-white.ps1` to remove leftover white gaps
3. **White background with white shirt** (cannot cut directly, it would hole) → have Codex make a green background from that image (keeping the same character), then cut. Never feed a white-background-plus-white-shirt image straight into `cutout.ps1`
4. No image from the owner → generate a new FiveM character, GTA V style, slightly rough skin, suit, rim light; use posters in posterphoto only as style reference, never copy faces

In every case: adults only. If Codex or Gemini refuses, never look for a workaround; tell the owner, then cut the original image yourself

**If the owner gives their own character image, use that one only and never have AI redraw the whole body.** The owner once ordered a pose and outfit change; the Codex result warped face/build until they said "แปลกไปเลย" (looks off) and ordered "อยากได้รูปแนวๆ ต้นฉบับ" (want images like the original). The order that worked:
1. **Nothing to change** → `cutout-white.ps1` cuts from original pixels (sharpest, full resolution); see "Cutting from an original image on white" below
2. **Owner asks to change hair color/head ornament** → have Gemini **fix only the spot** (`agy-gen.ps1`, edit-only prompt in `character-prompts.md`), sending the original as ref, changing only what was ordered, moving the background to green, then `cutout.ps1 -Chroma`. Test result: face, expression, glasses, hand gesture, outfit, frame matched the original; changes were as ordered; watermark, stickers and cartoon print on the outfit were removed too. Resolution is only ~1024 px (1.4x upscale at h .66 is still acceptable, beyond 1.6x goes soft)
3. Asked to change pose or outfit → use Codex (above), but tell the owner the face may drift and let them check first
**Couple images:** do not split people from original pixels; one person's arm wraps behind the other, and cutting leaves a floating arm. Use both on one poster (owner accepted), or if only one is needed have Gemini delete the other and make a green background

**Cutting from an original image on white (`cutout-white.ps1`)**: a white shirt on white cannot be separated by color, so trace polygon lines along the edge: read pixel coordinates from a grid-overlay image (`scratchpad\grid.ps1` or your own script with System.Drawing), then specify `-Keep` (around the body, loose at hair, tight at white shirt) `-Free` (hair/gap areas where white can be removed deeply) `-Drop` (stickers) `-Crop`. For couple/dark characters use `-Pocket 0 -Halo 0`, otherwise white areas inside the body (collar, white glasses frame) become holes. Check `.check.jpg` every time

**Codex prompts in PowerShell:** never write `@('a','b',$base+'ข้อความ')` because `+` becomes array concatenation and the prompt shrinks to just `$base` (Codex asks back or ignores outfit/pose). Assemble the text into a string variable first, then put it in the array, and check the prompt file length before running

**Pose and outfit:** each tier a different person, hairstyle and outfit pattern (e.g. hex-pattern hoodie, herringbone suit, camo jacket). Codex tends to keep the straight standing pose of the original, so the prompt must state clearly "ห้ามท่ายืนแขนตก ลำตัวหมุน 30 องศา" (no standing with arms down, torso turned 30 degrees) and what each arm does. Requested hand signs do not come out every time; check the actual image and tell the owner plainly if it does not match the requested pose

## Steps for a Support set

1. Get complete data first: items + quantities per tier, real item icon files, each tier's character, page name and footer links, logo. Never invent them
2. **Copy the owner's original files into `work\src\` before touching them**, then work on the copies
3. Prepare characters (see above); check `.check.jpg` and view the actual generated image every time
4. Copy a template by item count, edit `theme`, `accent2`, `heroes[0]`, `title.lines`, `items.list`, `footer`, save in the job folder
5. Render, view the image, run the checklist, fix and re-render; do every tier with identical positions
6. Deliver and state limits plainly (pose mismatch, watermark, copyright, translated text)

## Rules for the owner's files (mistakes have happened)

- **Never delete the owner's original images because you decided they were "unused"**: the owner may use them again (4 character images in the job folder were once deleted during cleanup and could not be recovered because PowerShell `Remove-Item` does not use the Recycle Bin)
- If the owner orders deletion, list each file name to be deleted and get confirmation first, or move to an `_old` folder instead
- Only temporary files the skill itself created may be cleaned (`work\ai`, `work\cut`, `.check.jpg`)

## Characters must pass this gate first

- Detached stickers or floating items (floating bear head) cut in with the body must be deleted or cropped out
- Hands or arms floating in from outside the frame (couple image cut mid-arm) displease the owner; cut them out or change character
- Copyrighted cartoon characters (Hello Kitty etc.) and artist watermarks (Nabe studio) must be reported to the owner; never delete silently (in the hair/ornament edit round, the owner ordered the red cat-shaped bow changed to another clip and Gemini removed the watermark; report plainly that it was removed)
- An image with a real background cannot be cut out; regenerate
- Red rim light from a generated image carries into posters of other colors; if it clashes, specify the rim light color in the prompt

## Support-specific checklist

- Face not covered by title, cards or light
- Names and quantities match the owner's data character for character, all items present
- Same card font size everywhere, readable, long names not overflowing tabs
- Angular frames, not rounded; name and quantity on the same line
- Card grid does not hit the footer or cover the title
- No leftover white gaps, floating arms/hands, or hard cut edges around the character (zoom around the body)
- Hair and skin colors not distorted by tint (for grey hair lower `grade`)
- Small blue/purple footer icons, logo top right
- Every poster in the set has identical positions, differing only in color and character

## Engine cautions

- `cutout.ps1 -Chroma` erodes 1 pixel in (`-Erode`) and despills green, so character edges have no green line. `cutout.ps1` uses only edge pixels near the brightest corner color as seeds, so black sleeves touching the image edge are not removed. If holes appear after cutting, lower `-Tolerance`. Pale hands on a white background may leak into the hand; use `-Tolerance 9-12`
- `erase-white.ps1` seed points (`-Seeds`) must sit on truly white pixels (check the color value first) and `-Bounds` must be tight; pale skin leaks if bounds are wide
- `isolate.ps1` cuts polygons along hair or clothing edges, never through a face. Hard cut edges show rim light as a line; hide them behind cards or use `fade`
- PowerShell: types from `Add-Type` vanish on each new command call, keep them in the same `.ps1` script; a function named `Erase` collides with the `Remove-Item` alias
- `fx.flare` radius is 0-1 of the long side (0.2-0.4); hundreds would blow out white
- Title column uses `align: center`, `justify: center`; `left` with a narrow box shrinks the title
- Source character images under 1,500px give a low-res warning. Codex images are about 1,000-1,250px; upscaling beyond 1.8x goes soft, film grain helps hide it
- In-game icons at 96-128px go soft when enlarged; tell the owner


