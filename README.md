# infrontofx-skill

A Claude Code skill pack for FiveM roleplay servers (`1nfx_*` resources): Lua and NUI/DUI code, UI design, props, maps, weapon skins, performance and posters. Type the task; the right skills load by themselves.

It is built and tested for Claude Code. The skills are plain `SKILL.md` folders, so other agents that read them can use a copy of this repo, without the automatic routing.

## Install

Everything (skills, live Blender, NUI browser, Anthropic's `skill-creator`):

```
/plugin marketplace add anthropics/claude-plugins-official
```

```
/plugin marketplace add baespy/infrontofx-skill
```

```
/plugin install infrontofx-full@infrontofx
```

Only the skills:

```
/plugin install infrontofx-skill@infrontofx
```

| Plugin | Gives | Needs |
| --- | --- | --- |
| `infrontofx-skill` | every skill below, the routing hook, and four skills that install with it: [superpowers](https://github.com/obra/superpowers), [ponytail](https://github.com/DietrichGebert/ponytail), [unslop](https://github.com/heydamir/unslop), [impeccable](https://github.com/pbakaus/impeccable) | bash (Git Bash on Windows), git |
| `infrontofx-blender` | live Blender 4.2+ through [rust-blender-mcp](https://github.com/EL4CTEO/rust-blender-mcp) | Node 18+, and its bridge installed in Blender once: `weapon-forge/references/blender-mcp.md` |
| `infrontofx-nui` | a real browser for NUI pages through [chrome-devtools-mcp](https://github.com/ChromeDevTools/chrome-devtools-mcp) | Node 22+, Chrome |
| `infrontofx-full` | the three above and `skill-creator` | the same |

Every MCP server adds its tool descriptions to each session (about 78 KB for Blender, 38 KB for the browser). Turn `infrontofx-blender` and `infrontofx-nui` off in `/plugin` when they are not in use.

Copy inside a project instead of a plugin: `git clone https://github.com/baespy/infrontofx-skill.git .claude/skills/infrontofx`, plus a `UserPromptSubmit` command hook in `.claude/settings.json` that runs `bash "$CLAUDE_PROJECT_DIR/.claude/skills/infrontofx/hooks/skill-router.sh"`.

## Skills

| Skill | Job |
| --- | --- |
| `infrontofx` | house standard for Lua 5.4 resources and NUI/DUI, router for the rest |
| `dev-flow` | think first, plan, debug to the root cause, least code, verify with evidence, review, handoff |
| `ui-forge` | gives each NUI page a look of its own, then polish, motion and review, with a scanner and a screenshot harness |
| `terse` | short Thai replies that keep every fact exact |
| `perf-forge`, `perf-architect` | find and fix lag; design cheaper systems |
| `sculpt-forge` | smooth, organic shapes from signed distance fields |
| `prop-forge` | branded props: signs, ATM, safe, crates, markers; realistic props from a turnaround picture with LODs and a pass/fail gate |
| `map-forge` | maps for 144-200 FPS, modular kit, scatter; placement, roads, buildings with rooms, lamps and LOD checked against the live world |
| `car-forge` | new cars, edits of game cars, liveries on the UV template, drive harness |
| `anim-forge` | emotes, dances from a video, moving props, checks of the animations a script plays, camera shot previews |
| `concept-forge` | one board of 3 or 4 different looks to pick from before a build |
| `weapon-forge` | weapon skins, particles, hit and kill screens, sounds |
| `poster-forge` | support, welfare and giveaway posters |
| `help-inf-skills` | `/help-inf-skills` lists all of it |

superpowers, ponytail, unslop and impeccable are installed from their authors' repositories at fixed commits. In FiveM work the house rules win over them; `TOOLING.md` says what each one adds. ui-ux-pro-max, ui-craft and caveman are built into the skills above, so do not install those next to the pack. `references/skill-map.md` shows where every name and command ended up, and `originals/` holds unchanged copies for work outside FiveM or for a copy install without plugins; they never load by themselves.

## Cache folder

Work files, renders, builds, screenshots and temp files go to the folder in `INFRONTOFX_CACHE`. Set your own in `~/.claude/settings.json`:

```json
{
    "env": {
        "INFRONTOFX_CACHE": "D:/infrontofx-work/cache"
    }
}
```

Not set: `work/` in the project and the system temp folder. Backups and finished files always stay in the project. `work/<job>/source` holds the only copy of models, so do not empty the folder blindly.

## Tools

Node 22+:

```bash
node scripts/lint-resource.mjs <resource-folder>
```

```bash
node scripts/new-resource.mjs <name> --destination <path>
```

```bash
node scripts/audit-tools.mjs ledger <resource-folder>
```

```bash
node ui-forge/scripts/ui-scan.mjs <resource-folder>
```

```bash
node perf-forge/scripts/stream-audit.mjs resources --top=25
```

Props, maps and cars start through one launcher. It finds Blender, Sollumz, CodeWalker, csc, Python and the GTA V folder, says what is missing, and downloads the free parts (checked by SHA-256) into the cache:

```bash
node scripts/pipeline.mjs doctor
```

```bash
node scripts/pipeline.mjs setup
```

Check that the Blender and browser MCP servers really answer, then put the bridge into Blender once:

```bash
node scripts/pipeline.mjs mcp
```

```bash
node scripts/pipeline.mjs mcp bridge
```

Look up one engine fact, or one native from its official source, without reading whole files:

```bash
node scripts/lookup.mjs latent event source
```

```bash
node scripts/natives.mjs CreateVehicleServerSetter
```

| Tool | Checks |
| --- | --- |
| `scripts/lint-resource.mjs` | house rules, trust and lifecycle problems, manifest |
| `scripts/audit-tools.mjs` | every untrusted boundary of a resource, audit findings |
| `ui-forge/scripts/ui-scan.mjs` | scaling, contrast, remote assets, features newer than the game browser |
| `ui-forge/scripts/ui-shot.mjs` | drives a NUI page through its states and sizes, one contact sheet and a report |
| `perf-forge/scripts/stream-audit.mjs`, `perf-forge/scripts/perf-scan.mjs` | streamed asset memory; hot spots in Lua and NUI |
| `map-forge/scripts/blender/kit_check.py`, `map-forge/scripts/blender/scatter_props.py` | modular kit fit; placing trees and clutter |

The forge skills need Blender 4.2.3, some also Sollumz 2.9 with PyMateria and Windows PowerShell 5.1; each `SKILL.md` says what. `weapon-forge/scripts/doctor.ps1` checks the machine.

`poster-forge` needs an outside image generator (`agy-gen.ps1`, `codex-gen.ps1`) or finished artwork, because Claude does not draw pictures.

## Working on the pack

```bash
node scripts/validate-skill.mjs
```

```bash
node scripts/test-pack.mjs
```

The first checks structure, links and size budgets (root `SKILL.md` 10 KB, sub-skills 8 KB). The second runs the prompts in `tests/hooks/cases.tsv` through the hook, the fixtures in `tests/lint/` through the linter and `tests/ui/` through the UI tools. Routing words live in `hooks/skill-routes.tsv`: add a case for every prompt that routed wrong. Skill docs are English to save tokens; Thai stays in trigger words, player text and reports.

## Status

- The hook, linter, UI tools and plugin install are tested on Linux with every change; the plugin was also used on Windows 10.
- Props: built and exported with Blender 4.2.3 and Sollumz 2.9.1, not yet confirmed in game.
- Built from nothing to a passed gate on Linux with Blender 4.2.3, Sollumz 2.9.1 as an extension and no PyMateria: a prop from a mesh, a prop from a three-view picture, a modular kit (`node scripts/pipeline.mjs test prop`), and a street with its whole LOD chain (`node scripts/pipeline.mjs map lod_selftest demo <folder>`).
- Animations: a `.ycd` is written, read back and judged, and five broken clips are caught (`node scripts/pipeline.mjs test anim`). Ped clips, video and mocap need the owner's own ped extract and were not run here.
- `infrontofx-blender` drove a live Blender 4.2.3 window and `infrontofx-nui` answered with its tools, both on Linux. Cars, and every map job that needs the GTA V files, are not tested here. Nothing was tested in game.
- Maps: exported packages pass `inspect_map.py`; FPS has to be measured on a running server.

## Notes

- Never commit secrets (webhooks, tokens, passwords).
- Reference pictures from other creators give direction only; never copy names, logos, mascots, models or textures.
- Escrowed resources (`.fxap`) are never decrypted or edited.

Credits and licences of adapted work: `references/credits.md`. License: MIT.
