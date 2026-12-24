# Tools

Both run on Node 22+ with nothing to install. Neither starts FiveM: they check the page, not focus, `cb` or the server.

## ui-scan.mjs

`node ui-forge/scripts/ui-scan.mjs <html folder or files> [--json] [--strict]` reads HTML, CSS, JS, Vue and Svelte. Exit 1 on errors (`--strict`: also on warnings).

| Level | Rules |
| --- | --- |
| error | `remote-asset`, `full-screen-blur` (black screen in CEF), `browser-dialog` (`alert`, `confirm`, `prompt`) |
| warn | `large-blur`, `layout-motion`, `transition-all`, `slow-motion`, `tiny-text`, `off-scale`, `raw-px`, `low-contrast`, `emoji-icon`, `fake-button`, `filler-copy`, `button-type`, `missing-state`, `jumping-numbers` |
| info | `colour-glow`, `purple-gradient`, `gradient-text` (fine when the direction calls for them), `template-palette`, `infinite-motion`, `cef-support` (newer than Chromium 103), `type-scale` |

A warning can be right to ignore; say why in the report.

## ui-search.mjs

`node ui-forge/scripts/ui-search.mjs "<page and mood>" [--domain style|color|type|ux|product|reasoning|chart|font|icon] [-n 3]` searches the ui-ux-pro-max data in `assets/ui-ux-pro-max/`. Without `--domain` it prints matching products, their reasoning, styles, palettes and font pairs together. `fivem-pages.csv` there maps FiveM pages and Thai words to the nearest product types; add a row when a page is missing.

For work outside FiveM the rest of the data is there too: `--domain landing|platform|ux-platform|app|react|gsap` (landing pages, platform and dashboard styles, mobile rules, native apps, React speed, GSAP presets) and `--stack <name>` for 23 stacks such as `react`, `vue`, `nextjs`, `svelte`, `html-tailwind`, `flutter`, `swiftui`. Run it without words to see every name. `--domain font` searches 1,934 Google Fonts; Thai ones have `thai` in Subsets.

## get-font.mjs

`node ui-forge/scripts/get-font.mjs <name> [--weights 400,600] [--subsets thai,latin] [--out <folder>]` downloads one open font from the npm registry (Fontsource) and writes the `woff2` files, `<name>.css` and the licence. Names with Thai: `references/direction.md`.

## ui-shot.mjs

`node ui-forge/scripts/ui-shot.mjs <html folder> --scenario <file> [--out <folder>] [--only <state>] [--chrome <path>]`

Serves the folder, answers `fetch("https://<resource>/<callback>")` from the scenario, plays each state with a real mouse and keyboard, and writes one PNG per state and size, `sheet.png`, `sheet-2.png`, ... (12 per sheet, cropped to the interface) and `report.json`. Every state runs at 1080p on a bright and a dark background; the first state also at 720p, 1440p, 4K and 3440x1440. Without `--out` it writes to `ui-shots` in the cache folder (`INFRONTOFX_CACHE`, else the system temp folder). About 1-2 seconds per picture.

| Scenario field | Meaning |
| --- | --- |
| `page` | file inside the folder, default `index.html` |
| `open` | message (or list of messages) posted after `uiReady` |
| `callbacks` | reply per NUI callback: `body`, `delay` in ms, `status`, `fail: true` |
| `sizes` | sizes for the first state, from `720p`, `1440p`, `4k`, `ultrawide` |
| `states[]` | `name`, and optionally `message` (replaces `open`), `callbacks`, `steps`, `sizes` (extra sizes for this state; give the densest state `["720p"]`), `posts` (callbacks that must have been called), `closed: true` (nothing may stay visible) |
| `steps[]` | `click`, `hover`, `press` (held down), `type` with `into`, `key`, `wait`, `send` (another message); values are CSS selectors |

| Level | Checks |
| --- | --- |
| error | `page-error`, `missing-file`, `remote-request`, `missing-selector`, `off-screen`, `blank`, `still-painting`, `missing-post` |
| warn | `one-action`, `font-families`, `table-numbers`, `selected-item`, `clutter` (limits in `references/craft-floor.md`), `console-error`, `no-ui-ready`, `covered`, `small-target`, `small-text`, `clipped-text`, `text-overflow`, `low-contrast` |
| info | `hit-area`, `pure-black`, `soft-contrast`, `infinite-motion`, `clipped-text` with an ellipsis, `contrast-by-eye` (text over an image or gradient), `other-resource` (an image from another resource, drawn as a grey square) |

Contrast is measured against a plain sky or night colour and skips text over images and gradients, and lines and shapes drawn in SVG: check those by eye. `ui-scan` compares text with `--panel` only, so text on a light card inside a dark panel can be reported wrongly. Three zeros do not mean finished: overlapping marks, seams and buttons that only look clickable are found by looking. A sheet shows composition; small text and icon alignment only show in the full-size PNG. A React or Vite project is built first and the `dist` folder is given.
