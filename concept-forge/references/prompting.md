# Prompting Gemini image models for concept art (checked December 2026)

Current image model when checked: **Nano Banana 3** (`gemini-nano-banana-3`), released 8 Dec 2026, in the Gemini app [1][2][5]. Models change: check before relying on any detail.
`[n]` = source at the end. `inference` = reasoning, not sourced. Quotes came through a fetch summariser: open the page before relying on exact wording. Model cards, blogs and tests below are mostly API runs, not the web app.

## A. Rules

### Wording, length, order
- Describe a scene in sentences; do not list keywords ("Describe the scene, don't just list keywords") [6][11].
- More detail gives more control [3][6]; short prompts also work [9][10]. No official best word count was found.
- Order for a new picture: Subject + Action + Location + Composition + Style/specs [2].
- Order for an edit: Change + Target + Material/colour + Keep clause [2].
- For crowded scenes, build in layers or steps: background, midground, foreground [3][4].
- State what the picture is for; it steers choices [3][6][11].
- Start with "Generate an image of ..." so the reply is a picture, not text [4].
- Name camera and light: shot type, angle, lens ("85mm", "wide-angle", "low-angle", "top-down drone") plus the light source [3][4][6][9].
- Name materials concretely; use HEX codes for exact colours [2][4].
- Say the aspect ratio in words; in an edit add "Do not change the input aspect ratio" [6][31]. API default: output size follows the input image [3].
- Sizes: API 1K/2K/4K/8K, default 1K [3][4]; app downloads 2K on AI Pro/Ultra [7]. Upscale last, after approval [2].

### Reference images
- API limit 14 per prompt; for Nano Banana 3 the table reads up to 10 object + 4 character images, style references "not applicable" (re-check the table) [3]. App limit not published [7].
- Give every picture a number and a role, and say what **not** to copy from it ("Separate talent, palette, props, and location into clear numbered roles") [2][4].
- Point at targets by position, image number or a drawn coloured mark; ask to remove the marks [2].
- The app can save reference images/colours as a named style and call it with @name [5].
- Do not attach a whole earlier render as a material reference; attach a crop (one tester) [27].

### Editing a real screenshot
- End every edit with a keep clause naming what stays, then "Change nothing else" [2].
- A keep clause is a request, not a pixel lock; every round redraws the frame [26]. For exact pixels use a mask or select tool [2][7][26].
- Keep the output ratio equal to the screenshot's: one tester's biggest single fix for camera/geometry drift [27].
- One change per turn [2]; restate the keep list each round [26]. Another source says to batch changes you already know into one numbered request, because each round redraws [26] (conflict: batch at the start, single changes afterwards: inference).
- Branch 1-2 hops from a sharp master; long chains lose quality [2][28][29].
- Go back to the original screenshot, not the last output, when geometry matters [27].
- Added object: ask for its contact shadow and name the light direction; no shadow or a wrong one "reads as pasted in" [26].
- Scale: ask for "realistic scale and perspective" [30]. A person or known object with stated height as ruler is **inference**; no source tested it.

### Several views, night, plans
- Turnaround: name every view, same object, same scale, guide lines, plain ground [35][36] (character sources; props untested).
- Docs suggest getting more angles by iterating, one angle per turn, from an approved image [3]; upload clear references and give the object a name [9].
- Night: keep geometry, camera, crop; change only time and light, and name each light source [2][32].
- Plan/top view: the model is an illustrator, not a measuring tool; it added walls, changed labels, and dimensions did not add up [33]. One tester: aerial views fell back to three-quarter views [27]. A board's plan did not match its render [34].

### Negatives, literal words, text
- Describe the wanted thing: "empty cobblestone street", not "no cars" [2][3][4][6].
- Keep negatives for short exclusions ("no logos, no watermarks") and removals [2]. Google's own example also ends with a short "Avoid: ..." list [2].
- Naming a thing to exclude can make it appear (shown on DALL-E 3 / diffusion, not on Nano Banana) [37][38][39].
- "Cut anything you don't want drawn" [2]. Measured: "orange glowing heart" was drawn as a literal heart; write "glowing amber core" (our tests).
- Long ban lists plus "few large flat colour blocks" gave bland plastic toys here (our tests).
- Text: quote each string, give its role and font [2][9]. Do not ask for text if not needed; in our tests 4 "no text" prompts returned no usable lettering, but a logo-free prompt once still drew letters.
- Dimensions and small labels are unreliable; add them yourself afterwards [33].

## B. Prompt skeletons (inference, assembled from the rules)

**1. Fresh generation**
```
Generate a 16:9 image: <purpose, e.g. concept art for a FiveM <place>, seen in game>.
References: image 1 = <modelling quality/material density; do not copy its layout or buildings>. image 2 = <sky/light of our game>.
<Subject + the ONE main idea, 2 sentences>. <What people do there; two adults about 1.75 m standing at <spot> for scale>.
<Background, midground, foreground>. <3-4 materials with colour/HEX, where wear and small parts sit>.
Camera: <eye level | 45° aerial>, <lens>, <framing>. Light: <time, sun/lamps, direction>, soft contact shadows.
Style: <one line>. No text, no logos.
```

**2. Edit of a real screenshot**
```
Edit image 1 (the in-game screenshot). Add <one object> at <position, relative to two visible landmarks>.
It is <size, compared with something in frame>; <materials, colours>. Copy <material/shape only> from image 2, nothing else from it.
It stands on <surface> with a contact shadow; lit like the scene, shadow falling <direction>.
Keep the camera, framing, proportions, buildings, road, sky, people and daylight of image 1 exactly as they are. Do not change the aspect ratio. Change nothing else.
```

**3. Second view of the same object**
```
Image 1 is the approved <name>. Show the SAME <name> from <back | left side | top>.
Keep its shape, proportions, number of parts, colours, materials and size identical; parts not visible in image 1 continue the same design.
Same place and light as image 1, only the camera moves to <position>.
```
For a sheet: "one sheet, front / three-quarter / side / back, same scale on a common ground line, plain light grey background" [35].

**4. Night version**
```
Edit image 1: the same scene at night. Keep camera, framing, every object, proportion and position identical.
Change only time and light: <sky>, lit by <list each lamp/strip/window with colour and place>; surfaces stay readable, each lamp casts light onto what is next to it. Change nothing else.
```

**5. Plan / top view**
```
Turn image 1 into a straight top-down plan view of the same place, roof off, camera vertical, no perspective.
Keep every wall, door, window and object where it is, same count and proportions; add nothing.
No labels or dimensions.
```
Positions that matter come from a measured blueprint, not from this picture [33].

## C. Failure → fix

| Failure | Fix wording | Basis |
|---|---|---|
| Miniature / tilt-shift map | "eye-level in-game screenshot, deep focus, everything sharp, 24mm, real-size doors and people, distant haze"; do not write "diorama", "miniature", "model" (these words are used to *get* the look [41]) | inference + [41] |
| Plastic toy | name real materials with surface wear, layered parts and trims, one light source; drop "few flat colour blocks" | [2][30], our tests |
| Over-smooth / render look | concrete texture words, "minor surface wear", "specify one real light source" | [2][30] |
| Symmetric pedestal / product shot | put it in its real spot from a real frame; describe off-centre composition and uneven use | (our tests), asymmetry [30] |
| Generic sci-fi glow | name every light and its fixture; "one emissive accent", "lit only by ..." | [2], our tests |
| Floating object | "base rests on <surface>, soft contact shadow where they touch" | [26] |
| Wrong shadow / pasted-in | state light direction; "match the shadows of the scene" | [2][26] |
| Wrong size | compare with a named thing in frame; give metres | inference, [30] |
| Too many ideas | one main idea and one hero moment; rest is supporting; split variants into separate chats | inference |
| Scene changed by edit | keep clause; same ratio; mask / select / circle the area | [2][7][27] |
| Camera pulled back / recomposed | same aspect ratio; "keep framing"; overlay result at 50 % to check | [27] |
| Quality decays over turns | restart from the master; 1-2 hops | [2][28] |
| Big change done timidly (NB3) | spell out the new geometry | [34] |
| Dark material looks damaged | "intact and newly built" | [34] |
| Literal word drawn | rename the thing by its look, not a metaphor | (our tests) |

## D. Sources (all accessed December 2026)
Opened (O):
1. https://blog.google/innovation-and-ai/models-and-research/gemini-models/nano-banana-3/ (8 Dec 2026, upd. 9 Dec) O
2. https://cloud.google.com/blog/products/ai-machine-learning/ultimate-prompting-guide-for-nano-banana (9 Dec 2026) O
3. https://aistudio.google.com/docs/image-generation (undated; redirect from ai.google.dev; read to char 300000 of 356984) O
4. https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/capabilities/gemini-image-generation-best-practices (undated) O
5. https://blog.google/innovation-and-ai/products/gemini-app/nano-banana-3-gemini-app/ (8 Dec 2026) O
6. https://developers.googleblog.com/en/how-to-prompt-gemini-2-5-flash-image-generation-for-the-best-results/ (28 Aug 2025, older model) O
7. https://support.google.com/gemini/answer/14286560?hl=en&co=GENIE.Platform%3DDesktop (undated) O
8. https://deepmind.google/models/gemini-image/prompt-guide/ (undated) O
9. https://deepmind.google/models/nano-banana/prompt-guide/ (undated) O
10. https://blog.google/products-and-platforms/products/gemini/image-generation-prompting-tips/ (26 Aug 2025) O
11. https://dev.to/googleai/nano-banana-pro-prompting-guide-strategies-1h9n (27 Nov 2025) O
12. https://blog.google/products-and-platforms/products/gemini/prompting-tips-nano-banana-pro/ (20 Nov 2025) O
13. https://blog.google/products/gemini/nano-banana-tips/ (2 Oct 2025) O
26. https://runware.ai/docs/models/google-gemini-nano-banana-3/guides/editing-images (undated) O
27. https://secondrender.ai/ai-rendering/nano-banana-architecture (19 Sep 2026, older model) O
28. https://note.com/metalmickey/n/nd9bfcbbe8bbb?hl=en (20 Dec 2025, older model) O
30. https://geminiomniprompts.org/blog/nano-banana-prompts-for-realistic-photos/ (21 Jul 2026) O
31. https://github.com/nereo-io/awesome-nano-banana-3-prompts (partly read) O
33. https://homecanvasai.com/nano-banana-floor-plan (8 Dec 2026, vendor) O
34. https://www.meltflexai.com/blog/nano-banana-3-architecture-prompts (8 Dec 2026, vendor) O
37. https://arxiv.org/abs/2404.15154 (2024) O
42. https://www.weshop.ai/solutions/ai-photo-generation/car-photo-editing-prompts (undated) O
43. https://www.renderahouse.com/blog/nano-banana-architecture-prompts (Oct 2026, vendor) O
44. https://github.com/tong0619453646-dev/awesome-nano-banana-2.1-prompts (index only) O
45. https://github.com/ZeroLu/awesome-nanobanana-pro (partly read) O

Search result only (S):
29. https://awen.mov/posts/the-hidden-cost-of-iterating-with-nano-banana-pro S
32. https://www.rundiffusion.com/nano-banana-pro-prompt-guide S
35. https://www.imagine.art/insights/nano-banana-prompts S
36. https://nanoprompts.org/use-cases/character-creative-transformation/three-view-generation S
38. https://machinelearning.apple.com/research/transporting-activations S
39. https://openaccess.thecvf.com/content/CVPR2024W/ReGenAI/papers/Hwang_Do_Not_Think_About_Pink_Elephant_CVPRW_2024_paper.pdf S
40. https://kie.ai/blog/what-is-neon-banana-3 S
41. https://heymarmot.com/inspiration/image/0e2bb87e-7302-4d09-a30b-f83381d07bfc S
46. https://venturebeat.com/technology/googles-nano-banana-3-is-here-and-now-lets-you-spot-edit-ai-images-upscale-to-8k-and-export-svgs-via-api S
47. https://arxiv.org/pdf/2612.17123 (multi-turn drift, Dec 2026) S
48. https://docs.cloud.google.com/vertex-ai/generative-ai/docs/multimodal/gemini-image-generation-best-practices S
