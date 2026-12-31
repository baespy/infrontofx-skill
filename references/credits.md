# Credits

Material in this pack that was studied from other public repositories and restated in the house standard (own wording, house code style, `1nfx_lib`, `Core`, no comments). Except where a row says a file was adapted or copied, nothing was copied verbatim and no script from them is shipped, and no installer was used. Facts that came from them and were not reproduced here are marked as such in the file that holds them.

| Source | License | What it informed |
| --- | --- | --- |
| [b3sty191/b3sty-skill](https://github.com/b3sty191/b3sty-skill), Copyright (c) 2026 b3sty | MIT | Event exposure and `source` rules, give-value and ACE hardening, built-in client event notes, server hardening and operations (`skills/common/server-hardening.md`), rate-limit and OneSync numbers (`memory/engine-limits.md`), common errors (`memory/common-errors.md`), save and trade patterns (`memory/patterns.md`), database failure modes, the audit method (ledger, verdicts, severity anchors in `references/audit-findings-schema.md`), planted-bug evals (`tests/audit/`), review questions in `checklists/review.md` |
| [SakEasy/fivemmap-skill](https://github.com/SakEasy/fivemmap-skill), Copyright (c) 2026 SakEasy, commit `b93fc7d` | MIT | `prop-forge/pipeline/`, `map-forge/pipeline/`, `tools/`, `car-forge/`, `anim-forge/`, `concept-forge/`, `ui-forge/scripts/measure/`, `ui-forge/references/craft-floor.md`; changed: one launcher, paths found by themselves, Node 22 support, faster DXT1 encoder, comments removed from JS, own SKILL texts. Second pass on 2026-12-31 (same commit): lessons checked against the game files in `map-forge/references/clean-yards.md` |
| [b3sty191/b3sty-skill](https://github.com/b3sty191/b3sty-skill), commit `c3e8338`, second pass | MIT | `skills/common/` files `server-facts`, `client-facts`, `voice`, `colshapes`, `http-files`, `vehicles-peds`, `shared-client-state`, `cross-runtime`, `input`, and corrections across `skills/common/` and `memory/`; reworded, no copy in the pack |
| [baespy/infrontofx-fivem](https://github.com/baespy/infrontofx-fivem), Copyright (c) 2026 infrontofx | MIT | Pattern-based source triage ideas behind the new lint rules (`broadcast`, `frame-work`, client secret surface), the "triage is not an audit" caveat, the manifest secret-surface check |
| [nextlevelbuilder/ui-ux-pro-max-skill](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill), Copyright (c) 2024 Next Level Builder | MIT | Trimmed data tables in `ui-forge/assets/ui-ux-pro-max/` (licence beside them); own search script |
| [heydamir/unslop](https://github.com/heydamir/unslop), Damir Sokolovsky | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | `ui-forge/references/unslop/`, `ui-forge/references/polish.md` and rules in `ui-forge/scripts/ui-scan.mjs`; changed: adapted to FiveM NUI, web-page parts removed |
| [pbakaus/impeccable](https://github.com/pbakaus/impeccable) | Apache-2.0 | `ui-forge/references/impeccable/`; changed: adapted to FiveM NUI, web, mobile and CLI parts removed. Licence text beside the files |
| [educlopez/ui-craft](https://github.com/educlopez/ui-craft), Copyright (c) 2026 Eduardo Calvo | MIT | `ui-forge/references/ui-craft/`; changed: adapted to FiveM NUI |
| [transitions.dev](https://transitions.dev), Copyright (c) 2026 Jakub Antalik | own licence, library not redistributed | Timing scale and rules in own words in `ui-forge/references/motion.md`; no snippet or library file is included |
| [obra/superpowers](https://github.com/obra/superpowers), Copyright (c) 2025 Jesse Vincent | MIT | `dev-flow/references/superpowers/` and ideas across `dev-flow/`; changed: no git, no test-first |
| [DietrichGebert/ponytail](https://github.com/DietrichGebert/ponytail), Copyright (c) 2026 DietrichGebert | MIT | `dev-flow/references/ponytail/`; changed: no comments in code |
| [JuliusBrussee/caveman](https://github.com/JuliusBrussee/caveman), Copyright (c) 2026 Julius Brussee | MIT / Apache-2.0 | `terse/references/caveman/`; changed: Thai replies, setup and hooks removed |
| [multica-ai/andrej-karpathy-skills](https://github.com/multica-ai/andrej-karpathy-skills), [mattpocock/skills](https://github.com/mattpocock/skills) | see each repo | Simplest working code, surgical edits, handoff notes in `dev-flow/` |
| [EL4CTEO/rust-blender-mcp](https://github.com/EL4CTEO/rust-blender-mcp) | Apache-2.0 | Started from npm by the `infrontofx-blender` plugin, not copied |
| [EL4CTEO/blender-skills](https://github.com/EL4CTEO/blender-skills), Copyright (c) 2026 EL4CTEO | MIT | The idea of kit checking and rule-based scatter; own code in `map-forge/scripts/blender/kit_check.py` and `map-forge/scripts/blender/scatter_props.py` |
| [ahujasid/mcp-for-blender](https://github.com/ahujasid/mcp-for-blender) | MIT | Fetching CC0 textures from Poly Haven in `map-forge/references/polyhaven-cc0.md` |
| [ChromeDevTools/chrome-devtools-mcp](https://github.com/ChromeDevTools/chrome-devtools-mcp) | Apache-2.0 | Started from npm by the `infrontofx-nui` plugin, not copied |
| [Fontsource](https://github.com/fontsource/fontsource) | MIT; each font keeps its own licence (OFL for the listed Thai fonts) | Downloaded on request by `ui-forge/scripts/get-font.mjs`, nothing included |

superpowers, ponytail, unslop and impeccable are also installed from their own repositories as plugin dependencies, unmodified and at pinned commits.

Unchanged copies of the seven skills above that allow it, with their licences and commits: `originals/README.md`.

Not imported: the generated native reference dumps of b3sty-skill (third-party terms, multi-megabyte), its ox_lib, ox_inventory, ox_target, QBCore, Qbox, VORP and RSG layers, RedM material, `escrow_ignore` and asset-escrow packaging advice (house manifests forbid `escrow_ignore`), convar-based secret storage (house secrets stay in server-only config files), the native C++ component notes, and the parallel-agent ideation mode (house rule: at most 1-2 sub-agents). The ideation frames idea in b3sty-skill adapts the method of the ADHD divergent-ideation skill (MIT, Copyright (c) 2026 ADHD contributors); the pre-mortem lines added to `dev-flow/references/think-first.md` are written independently.

## MIT licence text

Applies to the adapted files marked MIT above, each with its own copyright line. This is the only place in the pack that carries the notice for the folders without a licence file of their own (`prop-forge/pipeline/`, `map-forge/pipeline/`, `tools/`, `car-forge/`, `anim-forge/`, `concept-forge/`, `ui-forge/scripts/measure/`), so it stays with every copy of the pack:

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
