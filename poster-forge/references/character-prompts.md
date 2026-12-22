# Character prompts

Prompts that turn the owner's character image (in-game screenshot, cartoon or raw 3D) into an AAA-grade Semi-Realistic 3D character for posters. Two ways to use them

- **The owner generates themselves** on the Gemini / ChatGPT web or another tool: send them the Thai "Ready-to-paste block" below to copy
- **Claude generates** via `scripts/generate.ps1`: use the English prompt (more stable) under "English version", then `cutout.ps1 -Chroma`

Before writing the prompt, get these 4 from the owner; ask only for what is missing

1. Character image (image 1)
2. Pose reference image, if any (image 2); if none, pick a pose from the table
3. Facial expression
4. Framing (default: waist-up)

## Why the prompt must be built this way

- **Lock identity first, adjust style after.** The first sentence must state what must not change (face, skin tone, hairstyle, hair color, outfit, patterns and character details), otherwise the model "improves" outfit and face until it is no longer the same character
- **The pose image's role must be limited.** When a pose image is sent, write clearly "use only for pose and camera angle". Otherwise the model also pulls that image's face, outfit, held items or text
- **Guard against over-"realistic".** The word "สมจริง" (realistic) alone turns the face into a different real person. Add a sentence saying it is still the same cute 3D character, not a cartoon, not plastic
- **Pose and expression on separate lines** so they can be swapped per poster without rewriting the whole block

## Ready-to-paste block (Thai)

Fill the `<...>` parts before sending to the owner; delete unused parts, never leave empty brackets

```text
ใช้ภาพที่ 1 เป็นต้นแบบตัวละคร โดยคงเอกลักษณ์ใบหน้า สีผิว ทรงผม สีผม เสื้อผ้า และรายละเอียดของตัวละครทั้งหมดไว้เหมือนเดิม
<ถ้ามีภาพที่ 2: ใช้ภาพที่ 2 อ้างอิงเฉพาะ "ท่าทางและมุมกล้อง" เท่านั้น ห้ามนำใบหน้า เสื้อผ้า ของในมือ ตัวหนังสือ หรือโลโก้จากภาพที่ 2 มาใช้>

ปรับภาพให้เป็นสไตล์ Semi-Realistic 3D ระดับ AAA Game Character เน้นใบหน้าสมจริงแบบมนุษย์ ผิวเนียนละเอียดมีมิติ แสงและเงาธรรมชาติ ดวงตาสมจริง เส้นผมละเอียดเป็นเส้น แสงสะท้อนบนผิวอย่างนุ่มนวล ใช้แสงแบบภาพยนตร์ โทนสีละมุน องค์ประกอบภาพแบบถ่ายภาพจริง รายละเอียดคมชัดระดับ 4K แต่ยังคงความน่ารักและเอกลักษณ์ของตัวละคร 3D ไม่ให้ดูเหมือนภาพการ์ตูนหรือพลาสติก ฉากหลังสมจริง มีมิติและระยะชัดลึกอย่างเป็นธรรมชาติ

ท่าทาง: <ท่าทาง เช่น ยื่นมือเข้าหากล้อง / ถือมีดพุ่งเข้ากล้อง / ยืนกอดอก>
สีหน้า: <สีหน้า เช่น มั่นใจ ยิ้มมุมปาก>
ระยะภาพ: <เห็นถึงเอว / เห็นถึงอก / ครอปใบหน้าใหญ่> 4K
<ถ้าต้องการ: แสงขอบสี <สีธีม> จากด้านหลัง แสงหลักนุ่มที่ใบหน้า>
ไม่มีตัวหนังสือ ไม่มีโลโก้ ไม่มีลายน้ำ
```

Filled example (as the owner asked)

```text
ท่าทาง: เปลี่ยนท่าทางให้เหมือนภาพที่ 2
สีหน้า: มั่นใจ ยิ้มมุมปาก
ระยะภาพ: เห็นถึงเอว 4K
```

## Ready-made poses

If the owner has no pose reference, pick from this table and fill the "ท่าทาง" line. This work uses only the poses matching the two styles in `support-styles.md`: "hand or gun toward the camera" and "big calm face" (the moodboard image numbers in the table no longer exist; look at `references/targets/` instead)

| Poster use | Pose (Thai) | pose (English) | Image no. |
| --- | --- | --- | --- |
| Support / Welfare / Gang | ยื่นมือข้างหนึ่งเข้าหากล้องใหญ่ ๆ ใบหน้าคมอยู่ด้านหลัง | one hand reaching toward the camera in strong foreshortening, face sharp behind it | 0, 7 |
| Gacha / weapon Skin | ถืออาวุธชี้พุ่งเข้ากล้อง อีกมือกำแน่น | thrusting a weapon toward the camera, other fist clenched | 4, 6 |
| Ranking / prizes | เอียงตัวเข้ากล้อง ยกอาวุธขึ้นข้างลำตัว สายตามองกล้อง | leaning in, weapon raised beside the body, eyes on the camera | 6 |
| General event, welcoming smile | ยืนเอียงไหล่เล็กน้อย ถือของประจำกิจกรรมไว้ที่อก | slight shoulder turn, holding the event prop at chest height | 2, 3 |
| Big cover face, calm cool | หันหน้ามองเฉียงผ่านกล้อง ก้มศีรษะเล็กน้อย | head tilted slightly down, looking past the camera | 10, 11 |
| Cute theme / mascot | กอดตุ๊กตาไว้ที่อก ยิ้มอ่อน เอียงคอ | hugging a plush at the chest, soft smile, head tilted | 8, 9 |
| Full-body action (use full-body framing instead of waist-up) | กระโดดกลางอากาศ แขนข้างหนึ่งเหยียดเข้ากล้อง | mid-air jump, one arm stretched to the camera | 7 |

## Expressions

| Thai | English |
| --- | --- |
| มั่นใจ ยิ้มมุมปาก | confident smirk, one corner of the mouth raised |
| ยิ้มอ่อนโยน เป็นมิตร | warm gentle smile |
| เย็นชา นิ่ง | calm cold stare, lips closed |
| ดุ ท้าทาย | fierce challenging look, brows lowered |
| ตื่นเต้น ยิ้มกว้าง | excited wide smile showing teeth |

## Variables by poster type

Values to change when making a series. Keep the identity block and style block identical on every poster so the whole series has the same face

| Type | Framing | Rim light | Notes |
| --- | --- | --- | --- |
| Support Family / Gang | waist-up | deep crimson red | Leave side room for item cards; character close to the edge |
| Welfare square | chest-up, big face | cobalt blue | Face must be sharp, nothing in front of it |
| Gacha | waist-up | violet or toxic green | If green, generate with white rim light; see the green screen section |
| Ranking | waist-up | ember orange-gold | Prizes are a separate image, not generated together |
| Cute / festival | waist-up | pastel, soft light | Change "โทนสีละมุน" to the specific theme colors |

## English version (for `generate.ps1`)

`-Ref <ตัวละคร>[,<รูปท่า>] -Aspect 4:5 -Size 4K`: image 1 must be the character image, image 2 (if any) the pose image; `-Ref` order sets the image numbers

```text
Use image 1 as the character reference. Keep the exact face identity, skin tone, hairstyle, hair color, outfit and every character detail unchanged.
<If image 2 is given: Use image 2 for pose and camera angle ONLY. Do not copy its face, clothes, held objects, text or logos.>

Convert to a semi-realistic 3D AAA game character render. Human-realistic face, smooth detailed skin with depth and visible pores, natural light and shadow, realistic eyes, fine individual hair strands, soft specular highlights on the skin, cinematic lighting, soft muted color palette, photographic composition, 4K sharp detail. Keep the cute charm and identity of the 3D character: it must not look like a cartoon or plastic.

Pose: <pose>. Expression: <expression>. Framing: <waist-up / chest-up>.
<Optional: <theme color> rim light from behind, soft white key light on the face.>

Isolated on a perfectly flat solid #00FF00 background with no gradient and no floor shadow.
No green light on the subject. Keep the whole silhouette inside the frame except where cropped.
No text, no logo, no UI, no watermark.
```

If the owner wants a realistic background in the same image (as in the original prompt), remove the three green screen lines and add `Realistic background with natural depth of field, <สถานที่>.` But the result cannot be cut out for poster compositing; it is usable only as a full image or background

## Check the output every time

- Is it the same face? Eyes, brows, hairstyle, hair color, spots, moles, marks match the original
- Outfit, patterns, accessories match the original, nothing added or removed
- Pose matches the reference, with none of the reference's face or items carried over
- Hands have five fingers, not twisted; skin is not smooth plastic; eyes not dead
- No stray text, logo or watermark

Fix only the problem spot with "Continue editing the same image" in `image-prompts.md`; do not regenerate the whole image

## Child-faced characters (tested: Gemini web refuses)

A child-faced girl character (round face, big eyes, childlike proportions) asked for "ใบหน้าสมจริงแบบมนุษย์ ผิวมีรูขุมขน" (realistic human face, visible pores) was refused by Gemini web with "สร้างรูปภาพที่ไม่ปลอดภัยไม่ได้" (cannot create unsafe images). Never write prompts to get around the filter (e.g. claiming she is an adult). Do this instead

- For a character whose original is already a high-quality 3D render, skip the style conversion and cut out the original to use as is (ask for a transparent PNG)
- Use the "สมจริงแบบมนุษย์" (human-realistic) style prompt only on clearly adult characters
- Before writing the prompt, look at the actual image to see which character it is; do not guess from the file name

## What to tell the owner

- Results depend on the model. Faces often drift when the original is a very flat cartoon; supplying several angles (front, side) as images 1-2 helps keep the face
- A pose reference from another server's poster may be used for pose only; its characters, items and logos must not come along
- Generating on the owner's own web account spends their quota; generating via `generate.ps1` costs API money, so always state the price first

## Codex: the owner's character, change only pose and outfit (keep the face)

Use when the owner gives their own character image and says "เจนท่าทางและชุดใหม่แค่นั้น" (just generate a new pose and outfit). Tested with 3 3D characters on white: face, hairstyle, glasses, lip color and expression matched the originals

1. Crop a **close-up face image** of the character as a second image (`face_x.jpg`) and send Codex both: image 1 full picture, image 2 face. With one image only the face drifts into a generic pretty face
2. English prompt, assembled as one string before sending (never use `@('a','b',$base+'x')`):
   - "Image 1 is one of my roleplay characters ... image 2 is a close-up of the same face. This is an EDIT of image 1, not a new design."
   - "copy the face exactly as in image 2: eye shape and size, eyebrows, nose, lips and lip colour, blush, skin tone, facial expression, glasses; same hair colour, length, hairstyle, accessories; same 3D render art style"
   - "Change ONLY the pose of the body and the outfit as described." + the outfit (specific patterns) + the pose (what each arm does, torso turned 30 degrees, no arms hanging straight)
   - If they must look at the camera: "head turned to look straight at the camera, face brightly lit by a soft front key light" (if unspecified Codex keeps the head lowered as in the original and the face sinks into shadow)
   - Couple images: "the man in image 1 only, remove the woman completely"
   - "No watermark, signature, logo, floating stickers, doodles, text or extra objects. Waist-up, head fully inside the frame with space above, five fingers per hand. Background perfectly flat pure green #00FF00, no shadows. Square 1:1." + "Add a subtle <theme color> rim light"
3. Copyright: if the character has copyrighted items (Hello Kitty), order it not to draw the face/sticker, then tell the owner that a red bow of that shape is still a signature of the cartoon character
4. Run: `scripts/codex-gen.ps1 -Ref full.jpg,face.jpg -Prompt $p -Out gen.png` or `-Batch jobs.json` (in parallel, see `templates/codex-jobs.example.json`), then `cutout.ps1 -Chroma` (`-Erode 1` is already the default)
5. Compare each result side by side with the original; if the face drifts, regenerate and stress the drifting point. For an original expression (e.g. mouth open in surprise), never write "friendly/smile" because it changes the expression

## Gemini: targeted fixes, camera angle and hazy backgrounds (`agy-gen.ps1`)

Tested with 3 of the owner's 3D characters on white: face, expression, glasses, hand gesture and outfit matched the originals, changing only what was ordered; better than having Codex redraw the whole body (face drifted so the owner said "แปลกไปเลย", it looks off). How to write:
- Start "Edit the reference picture. Keep this exact same character: identical face, identical <expression>, identical <glasses>, identical <outfit>, identical camera framing and 3D game-avatar render style and lighting." then **"Change ONLY these things:"** followed by the wanted items (1) (2) (3)
- Name the hair color shade precisely ("soft pastel lavender-pink with a subtle lighter gradient at the tips", "icy silver-blue with a gradient towards deeper blue at the ends", "bright silver-white" / "deep crimson burgundy red") and say "same hair shape and strands"
- For head ornaments name the old + new item ("the big teddy bear on top of her head is replaced by a small white satin ribbon bow"); swap copyrighted items (cat-shaped bow) for generic ones (butterfly clip, star clip)
- Remove stickers, watermarks, studio logos and cartoon prints on the outfit in the same sentence
- End with: "Replace the whole white background with one flat solid chroma-key green (#00FF00), no gradient and no shadow on the background. Do not add any other object. Same composition as the reference."
- Send the original image as `-Ref`; for couple images state for both people what changes on whom

**Change camera angle / show the full outfit** (owner complained "เสื้อตัวละครขาด", the character's clothes are cut off): send two refs (1 = the hair-recolored image, 2 = the original to see the outfit) and order "Change ONLY the camera framing: pull the camera back and show her from the top of her head down to her thighs (knees for a long dress, hips for a couple), standing, a slight three-quarter turn, with the complete outfit visible and not cropped... She occupies the centre about 55 percent of the width with green margin on both sides. Portrait 3:4 image." For parts of the outfit the original does not show (skirt), specify them yourself to match the outfit (e.g. a plaid skirt in the same color as the tie) and tell the owner AI added that part

**Stepped-up hazy background** (add `-Ref` of 1 poster of similar color from the posterphoto folder as light mood only):
"Create a cinematic abstract POSTER BACKGROUND only, square 1:1, in the lighting and colour mood of the reference poster but with NO characters, NO people, NO text, NO logos, NO icons, NO UI frames, NO objects, NO cars. Dreamy, hazy, airy and very colourful across the WHOLE frame: soft volumetric fog and haze layers, a large glowing light bloom in the upper-left, soft light rays, floating glowing dust and ember particles, many big and small out-of-focus bokeh discs at different depths, a few thin glowing light streaks, subtle film grain. IMPORTANT: the lower third of the image must stay just as rich in colour and light as the top: no black band, no dark strip, no empty black ground at the bottom, no hard dark vignette; the darkest areas must still be a deep saturated tone of the theme colour, never black. Keep the right-centre area a little calmer so a title can sit there. Do not draw rings, circles or concentric waves. Colour theme: <vivid crimson red with warm orange-gold highlights and deep wine-red shadows | vivid violet purple with magenta-pink highlights and deep indigo shadows | vivid cobalt blue with cyan highlights and deep navy-blue shadows>."
The first round that said "lower 35 percent darker and calmer" produced a dark bottom area, which the owner criticized as a black band; never write it that way


**"X-slab" sample-image style (latest round)** background prompt (send `-Ref` of 1 similar-color sample poster and order it not to draw the people/text/cards in it):
"Create a cinematic poster BACKGROUND only, square 1:1, copying the mood, composition and texture of the reference poster but ignoring the person, the title text and the item cards in it (do not draw any of them). Very dark, moody, single-colour toned image: two large diagonal torn-paper slabs crossing behind the centre to form a big X shape, rough torn edges, a fine halftone and woven dot texture on the slabs, a soft hard-edged spotlight beam falling diagonally from the upper-left, a small bright anamorphic lens flare to the right of centre, heavy fine film grain, dark vignette in the corners, subtle dust. NO people, NO faces, NO text, NO logos, NO cards, NO objects. The whole frame is toned in ONE colour family, deep and rich, and even the darkest areas keep a hint of that colour (never pure black). Colour theme: <deep crimson red with hot pink-red glow on the slabs | deep violet purple with magenta glow on the slabs | deep cobalt navy blue with electric blue glow on the slabs>." (all three colors worked first round)
Medium close-up character prompt: "The reference image is the character to keep EXACTLY: <list of items to keep including the new hair color, and state in capitals that the hair must keep the new color, not the old one> Change ONLY the camera framing: a medium close-up portrait from the top of <accessory> down to the waist, the head (from the top of the hair to the chin) occupying about 45 percent of the image height and centred, the shoulders and clothes filling the rest of the frame down to the bottom edge with no gap at the bottom. Do not crop the top of the hair or the accessory. Flat solid chroma-key green background (#00FF00)... Square 1:1 image."
**Lesson:** sending the original as a second ref made Gemini revert the hair to the old color (purple hair became brown). Send only the hair-recolored image as the single ref, and stress the hair color in capitals in the prompt


**Wide 2:1 stream-room background (Streamer, no ref needed)**, owner ordered "เปลี่ยนพื้นหลังบ้าง" (change the background for a change) from X-slab: "Create a cinematic wide poster BACKGROUND only: a 2:1 ultra-wide panoramic landscape image, twice as wide as it is tall. A dreamy out-of-focus game-streaming room at night, seen as pure atmosphere: rose magenta-pink and soft violet neon LED light strips running along the walls and shelves, a big glowing circular ring-light and monitor glow far in the distance, all completely blurred, many big and small round bokeh discs ..., soft volumetric haze and light rays, a gentle anamorphic lens flare, fine film grain and a soft dark vignette. Everything is heavily blurred, abstract and atmospheric, with no sharp objects. The left-centre area is a calm soft glow where a character will stand, and the right side is slightly darker and calmer so a title can sit there. NO people, NO faces, NO text, NO letters, NO logos, NO signs with writing, NO UI, NO screens showing pictures, NO cards. The whole frame is toned in ONE rose magenta-pink colour family, rich and saturated; even the darkest areas keep a deep plum tone, never pure black, and there is no black band at the bottom." (worked first round, output 1376×768). Beware the bright ring light around x .6 of the image: place the title below the ring, not over it

**Heavily decorated career-theme background (no ref; worked first round in both 2:1 and 1:1)** "Create a dreamy, hazy, richly decorated POSTER BACKGROUND only: a 2:1 ultra-wide panoramic landscape image [or square 1:1]. Theme: live streaming and gaming content creator culture. Soft glowing rose-pink fog and volumetric haze over the whole frame, big out-of-focus bokeh discs, light rays and sparkles, and MANY floating semi-transparent glowing streamer-themed objects and icons at different depths, some sharp and some blurred: a pink LIVE record badge with a red dot (the word LIVE is the only text allowed), chat bubbles filled with hearts and emoji faces (no readable words), heart and thumbs-up reaction icons, a play-button triangle, a gaming headset, a studio microphone, a webcam, a game controller, a subscribe bell, a neon ring light, pixel hearts and pixel stars, blank glowing floating UI windows, rising like-count bars, confetti and glitter. Keep the left-centre 40 percent calm, soft and uncluttered because a character will stand there, keep the middle of the right half fairly calm for a title, and put the dense decoration around the edges, the top and the bottom corners. Heavy visible fine film grain, soft bloom glow, dreamy haze. NO people, NO faces, NO real brand logos (no Twitch, no YouTube, no Discord), no other text. The whole frame is toned in ONE rose magenta-pink colour family with soft violet accents; even the darkest areas keep a deep plum tone, never pure black, and there is no black band anywhere." Swap the icon list to the theme (gang = guns/coins etc.), no real brand logos. Bottom-row icons of a wide image are often hidden by the character; move the character to the side with fewer icons

**New outfit/hairstyle/held item (Streamer)**: send `strm_edit.png` (the edited image) as the single ref: "Keep this exact same character: identical face, expression, glasses, blunt bangs, star clip, pose ... The hair colour stays BLACK. Change ONLY: (1) the hairstyle: the two low pigtails are replaced by long straight BLACK hair worn half-up in a neat high bun ...; (2) the polka-dot shirt is replaced by an oversized black zip-up hoodie with soft pink drawstrings over a plain white t-shirt, no logos/text/patterns; (3) the plate with the tomato and the fork are removed and in the hand that held the plate she holds a pastel pink wireless gaming controller at chest height (generic design, no brand marks)." Worked first round (face, glasses, star clip unchanged; pose changed to holding the controller with both hands). Character is narrower than before with no enclosed gaps needing fill-holes

**Character from another creator (Streamer)**: the source image had the creator's logo at the bottom, a faint watermark over the whole image and a Hello Kitty clip/embroidery. Step (a) prompt ordered all three in one sentence ("the white cartoon-cat hair clip ... is replaced by a small plain silver star hair clip; remove the cartoon cat embroidery on the shirt; remove every watermark, faint ghost text, signature and small round logo anywhere in the picture, including the faint lettering over her face and shirt and the small logo at the bottom centre"), worked first round, black hair stayed black. Always tell the owner the watermarks/copyrighted items were removed

**Changing clothes (tested; face/hair/pose fully kept)**: send the medium close-up as the single ref: "The reference image is the character to keep EXACTLY: <face, expression, glasses, hair color in capitals, ornaments, pose, camera angle, render style>. Change ONLY the clothes: replace <old outfit> with <new outfit>. No logos, no text and no patterns on the clothes. Flat solid chroma-key green background (#00FF00)... Square 1:1 image." E.g. "the white school shirt and the red plaid tie → an oversized soft lilac knit cardigan worn open over a plain white t-shirt, and a thin black choker necklace", "the white polka-dot dress and the white tote bag → a light-blue denim jacket worn open over a plain white fitted t-shirt, and a small silver pendant necklace, no bag"; for couples specify each person (man: black leather biker jacket with silver zippers over a white t-shirt, keeps his thin silver chain; woman: black cropped varsity jacket with thin red sleeve stripes over a black top). No star patterns/text/logos, to avoid copyright or brand problems
