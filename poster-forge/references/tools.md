# Tools and AI generation (full text)

Every script with its flags and the three generation routes, moved here from `SKILL.md` on 2026-11-24. The machine has no Python, Node or ImageMagick for this skill; everything runs on PowerShell and Chrome.

## Scripts

| Script | Purpose |
| --- | --- |
| `scripts/generate.ps1 -PromptFile p.txt -Out a.png [-Ref x.jpg,y.jpg] [-Aspect 4:5] [-Size 2K] [-Model pro\|fast] [-Count 1]` | Generate images with Gemini, up to 14 reference images, never overwrites existing files, shows estimated price |
| `scripts/render.ps1 -Spec x.json [-Out y.png]` | Render to PNG on the GPU, shows the GPU name used and `POSTER-WARN` warnings |
| `scripts/cutout.ps1 -In a.jpg -Out a.png [-Tolerance 26]` | Remove a flat background from the image edges inward to the subject, then crop tight |
| `scripts/cutout.ps1 -In a.jpg -Out a.png -Chroma` | Remove green screen, reducing green spill on edges |
| `scripts/cutout-white.ps1 -In a.jpg -Out a.png -Keep "x,y ..." [-Free ..] [-Drop ..] [-Crop ..]` | Cut a character from an original image on white even with a white shirt, using polygon lines (pixel coordinates), several polygons separated by `;`; for couple/dark characters add `-Pocket 0 -Halo 0` |
| `scripts/agy-gen.ps1 -Ref a.jpg[,b.jpg] -Prompt "..." -Out x.png` or `-Batch jobs.json` | Generate/edit images with Gemini via Antigravity CLI (no API key needed), many jobs in parallel; file names are set to start with `jobN_` to pair results with jobs and copied to `-Out`; check results by eye every time |
| `scripts/hero-prep.ps1 -In work\ai2\char_outfit.png -Out work\hero_char.png` | One step from a Gemini green background image: cut green → crop horizontally tight to the body (keeping full height) → upscale + sharpen, ready for `heroes[0].src` |
| `scripts/fill-holes.ps1 -In hero.png -Out hero_f.png [-Color '#1a0610' -MinArea 150]` | Find transparent gaps enclosed inside the character (not connected to the image edge) and fill them dark, so the gap between hair and neck looks like shadow rather than a bright background patch; use after hero-prep |
| `scripts/upscale.ps1 -In hero.png -Out hero_x.png [-Scale 1.6]` | Upscale an already cut character + sharpen (AI ~1000 px images onto a 1920 poster) |

**GPU rendering only.** If Chrome cannot use the real GPU, `render.ps1` stops and makes no PNG. Do not work around it by enabling software rendering or adding `--disable-gpu`; report the error message to the owner instead

**White background + white shirt.** `cutout.ps1` directly holes the shirt and hands; choose (1) `cutout-white.ps1` cutting from original pixels with polygon lines traced along the edge (sharpest, character unchanged) or (2) have Gemini make a green background from that image with `agy-gen.ps1` then `cutout.ps1 -Chroma` (use when the owner also asks to change hair color/ornament/camera angle). Check for artist watermarks before every use; see `references/support-styles.md`

Start `-Tolerance` at the default and raise gradually; clothes the same color as the background start to hole when too high. A mascot on dark grey tested fine at 40, but 55 holed the black trousers. Floor shadows may come along

## Gemini API (generate.ps1)

Prompt recipes and how to choose reference images are in `references/image-prompts.md`; read before writing any prompt. Prompts converting a character from the owner's image (keep face and outfit, change pose) are in `references/character-prompts.md`

1. Write an English prompt into `<name>.prompt.txt` in the job folder
2. Run `scripts/generate.ps1 -PromptFile hero.prompt.txt -Out hero_raw.png -Ref <character image> -Aspect 4:5`
3. View every resulting image; check face, hands, fingers, and no stray text or logos
4. For nearly right images, edit from that image by passing it as the first `-Ref` and ordering only the spots to change; do not regenerate the whole image
5. Cut the background with `cutout.ps1 -Chroma`, then put into `heroes` or `props`

Generation rules:

- **AI makes pictures only.** Never have it generate titles, numbers, cards or logos; render those from the spec only
- **In-game item icons must use real files.** Generate only items without a file, and tell the owner it is a generated image
- **Cost.** State the estimated price before generating; try poses with `-Model fast` (about $0.05 per 2K image) and make the real one with `-Model pro` (default, about $0.134 per 2K image); no more than `-Count 2` per round. If the same image still fails after 3 rounds, stop and show the owner
- **API key.** If the script reports no `GEMINI_API_KEY`, have the owner create a key at `https://aistudio.google.com/apikey`, enable billing (Free Tier keys cannot generate images, got error 429 "limit: 0", tested), and set it themselves with `setx GEMINI_API_KEY "<key>"`. Never ask them to paste the key in chat, never write it into a file, never print its value
- **If the API errors or blocks**, report the real message from the script, then adjust the prompt if it is a content issue; do not resend unchanged

## Codex CLI (codex-gen.ps1)

Original heading: Generate characters via Codex CLI (when the owner asks to change the whole pose/outfit the face may drift; if only hair color, ornament or camera angle changes, use Gemini below instead)

Codex on the owner's machine has a built-in image generator giving clean green screen images without watermarks, and keeps the owner's character face if a close face image is sent too. A wrapper script exists, no need to call `codex.exe` yourself:

```powershell
scripts\codex-gen.ps1 -Ref work\src\char.jpg,work\ai\face_char.jpg -Prompt $prompt -Out work\ai\gen_char.png
scripts\codex-gen.ps1 -Batch work\ai\jobs.json      # several characters in parallel (templates\codex-jobs.example.json)
```

The script finds `codex.exe` itself (it is in the VS Code extension, not on PATH), sends the prompt via stdin (because `-i` eats the next argument), separates a work folder per job, pulls images from `generated_images` in the log, and stops if the prompt is abnormally short (PowerShell `+` array concatenation bug). For prompts for the owner's character see `references/character-prompts.md` section Codex, then `cutout.ps1 -Chroma` and compare the real image with the original. If Codex refuses or asks back, the script reports FAILED; never look for a workaround, use the cut from the original image instead (`isolate.ps1` + `erase-white.ps1`)

## Antigravity CLI / Gemini (agy-gen.ps1, no API key)

Uses the owner's account; works for both **spot edits of original images** (change hair color, head ornament, camera angle, move background to green) and **generating poster backgrounds** through the wrapper:

```powershell
scripts\agy-gen.ps1 -Ref work\src\a.jpg -Prompt $prompt -Out work\ai2\a_edit.png
scripts\agy-gen.ps1 -Batch work\ai2\jobs.json -TimeoutSec 480      # many jobs in parallel (same format as templates\codex-jobs.example.json)
```

- Needs `--add-dir` of the job folder so agy can read reference images in headless mode (the script does this: copies refs into a temp folder per job). Without it agy answers "read_file permission auto-denied" and generates nothing; never fix with `--dangerously-skip-permissions`
- agy replies before the image is finished and saves its own file name under `%USERPROFILE%\.gemini\antigravity-cli\brain\<id>\`; the script watches that folder and copies new images. Parallel jobs once got swapped (the Newbie image landed under the Gang name), so the script orders file names starting with `jobN_`. **View every image** to confirm it matches the job before use
- Output ~1024 px (portrait 768x1376); use `upscale.ps1` to sharpen before putting on a poster; upscaling beyond 1.6x goes soft
- Tested prompts are in `references/character-prompts.md`, section "Gemini: targeted fixes, camera angle and hazy backgrounds"
- Use only with clearly adult characters; see "Child-faced characters". If agy refuses, never look for a workaround
