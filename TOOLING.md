# Tooling

Token saving, memory, the cache folder, plugins and MCP servers. Read this when choosing a tool or a way of working.

## Saving tokens

1. `SKILL.md` loads whole on every use: rules only. History goes to `PROGRESS.md`, details to `references/`.
2. Grep first, then read only those lines (`offset`/`limit`). Do not read a file again that was just edited.
3. A search over many files goes to one Explore agent that returns a summary.
4. Batch edits with a script that checks the text before replacing it.
5. The same job on many resources uses a brief in `*_BRIEF.md` instead of a new explanation each time.
6. Skill docs are English: Thai costs more tokens for the same meaning. Thai stays where it is the content: trigger words, player text, prompts and reports for the owner.
7. Every MCP server adds tool descriptions: enable one only while it is needed.

## Cache folder

`INFRONTOFX_CACHE` decides where unfinished work goes: `work/<job>/` folders, renders, builds, screenshots, downloads and temp files. The PowerShell, Python and Node scripts of the pack read it, and the plugin hook reminds the model of it. Each person sets their own path in `~/.claude/settings.json`; nothing personal is written into this pack:

```json
{
    "env": {
        "INFRONTOFX_CACHE": "D:/infrontofx-work/cache"
    }
}
```

- Not set: `work/` in the project, and the system temp folder for temp files.
- Backups (`_backup/`), `PROGRESS.md` and finished files stay in the project.
- `work/<job>/source/` holds the only copy of models and specs. Never empty the cache folder without asking the owner.
- `BLENDER` scripts started by hand, outside Claude Code, need the same variable: `setx INFRONTOFX_CACHE "<path>"`.

## Memory

- New owner rule → short in the Hard rules of `SKILL.md`, full text in `references/house-standard.md`.
- Lesson or result for one resource → `PROGRESS.md`.
- Engine fact or gotcha → `memory/`, with date and game build.
- Never the same thing in two places.

## Plugins

| Plugin | Gives | Needs |
| --- | --- | --- |
| `infrontofx-skill` | all skills and the routing hook; brings `superpowers`, `ponytail`, `unslop` and `impeccable` with it | git and access to GitHub while installing |
| `infrontofx-blender` | live Blender 4.2 or newer (`weapon-forge/references/blender-mcp.md`) | Node 18+, the bridge installed in Blender once |
| `infrontofx-nui` | a real browser: click, console, network, performance trace | Node 22+, Chrome |
| `infrontofx-full` | the three above and Anthropic's `skill-creator` | the same |

Worth adding by hand, not included:

| Plugin | Why not included |
| --- | --- |
| `lua-lsp@claude-plugins-official` | needs `lua-language-server` installed and warns about every FiveM native until configured |
| `security-guidance@claude-plugins-official` | reviews in the background and uses quota on every change; `dev-flow` audit covers it on request |
| `context7@claude-plugins-official` | useful only for React, Vue or Vite questions |

### The four that come along

`superpowers`, `ponytail`, `unslop` and `impeccable` are dependencies of `infrontofx-skill`: Claude Code installs them from their own repositories, at the commits pinned in `.claude-plugin/marketplace.json`, on a new install and on an update.

- In FiveM work the house rules win: `_backup` instead of git branches, no test-first on natives, no comments in code, a look per page from `ui-forge`. The routing hook repeats this with every FiveM task. Outside FiveM they work as their authors wrote them.
- `superpowers` adds its start text to each session. `ponytail` keeps a task list in `~/.config/ponytail/`; it sends nothing unless a webhook address is entered. `impeccable` checks UI edits through hooks and downloads its engine on first use.
- Do not disable or remove one of them: Claude Code then refuses to load `infrontofx-skill`. Install it again with `/plugin install <name>@infrontofx`.
- The same skill already installed from another marketplace loads twice: keep the `@infrontofx` one.
- New version: read what changed, then change the `sha` in the marketplace file and raise the pack version.

Do not add the original caveman, ui-craft or ui-ux-pro-max: their content is in this pack and they load on the same words. What each became here: `references/skill-map.md`.

The plugins start their server through `launch.mjs`: it installs the pinned version once into `<cache>/mcp/` and then runs it directly with Node, so there is no `npx` on every start and no `cmd /c` problem on Windows.

Check all of them in one go, with versions, tool count and start time:

```bash
node scripts/pipeline.mjs mcp
```

`MISSING` names the reason. The usual one is Node not on PATH. `node scripts/pipeline.mjs mcp bridge` puts the bridge into Blender once.

## Other MCP servers

| Server | Use | Rule |
| --- | --- | --- |
| `fivem-mcp` (`https://fivem-mcp.vercel.app/api/mcp`) | natives, manifest check, general FiveM questions | run by a third party without login: general questions only, never real code, config, webhooks, tokens, database passwords or the server address |
| `smidity-mcp` (`https://smidity.com/mcp`) | looks into `.ydr` and `.ytd`, converts GLB to a prop, explains crash dumps | the files are uploaded to a third party: only with the owner's yes for that file, never paid or escrowed assets |
| `claude-mem` | automatic memory | not recommended: stores everything on screen, secrets included, sends telemetry by default |

Without MCP: natives at `docs.fivem.net/natives`; Lua style with `scripts/lint-resource.mjs`; UI with `ui-forge/scripts/ui-scan.mjs` and `ui-forge/scripts/ui-shot.mjs`.

## Ideas taken from other projects

`references/skill-map.md` lists every outside skill, what was taken and what was left out. Licences: `references/credits.md`.
