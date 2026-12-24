# Originals

Copies of the skills this pack grew from, unchanged except where a row below says so. They are **not** registered as skills, so they never load by themselves and cost nothing until opened.

## When to open one

| Situation | Use |
| --- | --- |
| A FiveM resource, NUI page or Lua | the adapted guides: `ui-forge/references/playbooks.md`, `dev-flow/SKILL.md`, `terse/SKILL.md` |
| Something else: website, web app, mobile app, Discord bot, tool or library in git | the original below |
| The owner names a part that only the original has (worktree, test first, iOS look for an in-game phone, live editor, banner, slides) | the original below, also inside a FiveM project |

The owner's words come first, then `CLAUDE.md`, then the original. In a FiveM resource the house rules (OOP, no comments, contracts, `_backup`) still hold.

## What is here

| Folder | Start at | Only here |
| --- | --- | --- |
| `originals/ui-ux-pro-max/` | `originals/ui-ux-pro-max/ui-ux-pro-max/SKILL.md` | 23 code stacks, landing pages, mobile, icons, Google Fonts list, GSAP presets; `originals/ui-ux-pro-max/banner-design/SKILL.md`, `originals/ui-ux-pro-max/brand/SKILL.md`, `originals/ui-ux-pro-max/design/SKILL.md`, `originals/ui-ux-pro-max/design-system/SKILL.md`, `originals/ui-ux-pro-max/slides/SKILL.md`, `originals/ui-ux-pro-max/ui-styling/SKILL.md` |
| `originals/unslop/` | `originals/unslop/SKILL.md` | story videos, before and after snapshots, right-to-left and CJK text, reference pictures |
| `originals/impeccable/` | `originals/impeccable/SKILL.md` | iOS and Android, landing pages, comps, live editor, `init`, `document`, `generate` |
| `originals/ponytail/` | `originals/ponytail/ponytail/SKILL.md` | task to pull request, shortcut comments, help, gain |
| `originals/superpowers/` | `originals/superpowers/using-superpowers/SKILL.md` | git worktrees, test-driven development, sub-agent development, finishing a branch, writing skills, visual companion |
| `originals/ui-craft/` | `originals/ui-craft/ui-craft/SKILL.md` | landing, login and AI chat recipes, stack, modern CSS, accessibility; three fixed styles; 25 command files in `originals/ui-craft/commands/` |
| `originals/b3sty/` | `originals/b3sty/SKILL.md` | RedM, ox_lib, ox_inventory, ox_target, QBCore, Qbox; the long version of every engine fact, with sources. `node scripts/lookup.mjs <words>` finds the section |
| `originals/caveman/` | `originals/caveman/caveman/SKILL.md` | megacave, cavecrew, lean-build, safe-refactor, surgical-patch, migration, investigate-first, verify-and-stop |

transitions.dev is not here: its licence forbids publishing the library again, and this repository is public. The owner installs it for themselves with its own installer, `npx skills add Jakubantalik/transitions.dev`; when its skills are installed, use them for motion and keep `ui-forge/references/motion.md` for the limits of the game.

## Before running something from here

- `<skill-base-dir>` and `${CLAUDE_SKILL_DIR}` in a file mean the folder of that `SKILL.md`.
- Python scripts need Python 3 on PATH. `unslop` scripts need Playwright.
- `impeccable/scripts/impeccable` downloads its engine from GitHub on first use and checks it against `engine-checksums.txt`. Say so before the first run.
- `caveman-compress` and the logo and picture scripts send text or prompts to a model provider: ask first, never with secrets.
- `caveman-setup`, `caveman-discover`, `caveman-manage`, `caveman-optimize`, `caveman-learn` and `caveman-evidence-review` belong to the paid Caveman Cloud service and send LLM traffic or usage data through it. Only when the owner asks for that service by name.
- `caveman-stats` needs Caveman's own hooks, which are not included; `/usage` in Claude Code shows the same kind of numbers.
- `ponytail-task-to-pr` and the superpowers sub-agent workflow start many agents: tell the owner the cost first.

## Versions

| Source | Commit | Licence |
| --- | --- | --- |
| nextlevelbuilder/ui-ux-pro-max-skill | `08bf7cb` | MIT, fonts under OFL beside them |
| heydamir/unslop | `7b01aa9` | CC BY 4.0, Damir Sokolovsky |
| pbakaus/impeccable | `863e10a` | Apache-2.0 |
| DietrichGebert/ponytail | `c018488` | MIT |
| obra/superpowers | `522986d` | MIT |
| educlopez/ui-craft | `7899ade` | MIT |
| JuliusBrussee/caveman | `c5fea1e` | Apache-2.0, parts MIT |
| b3sty191/b3sty-skill | `c3e8338` | MIT; the two native reference dumps are left out (`scripts/natives.mjs` fetches natives from their source) |

Left out of the copies: test folders and files made for other agents. Each folder holds its licence. Do not edit files here; change the adapted guides instead.
