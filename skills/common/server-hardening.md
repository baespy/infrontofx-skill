# Server Hardening And Operations

Operator-level rules around the resource rules in `skills/common/security.md`: what `server.cfg` exposes, who can reach the console and the database, and how a live server saves state before it stops. Resource-level validation cannot make up for a soft server, and a hardened server does not excuse a trusting handler. Facts marked (external) come from public outside notes (checked there against FXServer 35945) and are not re-verified on this server; confirm against the artifact in use before relying on one.

## Contents

- Convar Exposure
- server.cfg Checklist
- Operator Access
- HTTP Handlers
- cfg Gotchas
- Saving Before A Restart
- Restarts And Dependents
- Pinning And Upgrading

## Convar Exposure

| Command | Who can read it | Use for |
| --- | --- | --- |
| `set name value` | every server resource through `GetConvar`; not clients | server-only settings that are not secret |
| `setr name value` | every client and every resource | settings a client may read (`sv_stateBagStrictMode`) |
| `sets name "value"` | everyone, published in `info.json` and the server list | public server info only |

- A plain `set` convar is readable by every resource unless the engine flagged it script-restricted. `add_convar_permission <resource> read <convar>` makes reads opt-in. It is accepted later too, but until the line runs every resource can read the value, so it stands above every `ensure`. Only `add_filesystem_permission`, `add_unsafe_worker_permission` and `add_unsafe_child_process_permission` are locked after the startup files (external).
- House secrets stay in server-only config files (`config/config.server.lua` in `server_scripts` only), see `skills/common/security.md` -> Secrets.
- Read a convar once at load (`GetConvar(name, default)`, always pass a default), never per frame.

## server.cfg Checklist

| Setting | Effect | Note |
| --- | --- | --- |
| `sv_scriptHookAllowed 0` | blocks ScriptHook-style client plugins | never enable on a public server |
| `sv_pureLevel 1` (or `2`) | rejects clients with modified game files | test with the player base first |
| `sv_requestParanoia 1` | blocks proxy-header floods on `info.json`, `dynamic.json`, `players.json` | 2 also blocks browser requests, 3 closes the socket; check server-list tools still work |
| `sv_filterRequestControl` | filters `REQUEST_CONTROL_EVENT`, the entity hijack and explosion-by-proxy vector | `0` off, `1` occupied vehicles older than the settle timer, `2` all player-controlled entities, `3` also settled non-player entities, `4` routes none; any non-zero value also blocks cross-bucket requests |
| `sv_enableNetworkedPhoneExplosions false`, `sv_enableNetworkedSounds false`, `sv_enableNetworkedScriptEntityStates false` | stop client-driven networked effects | audit resources that rely on them first |
| `setr sv_stateBagStrictMode true` | clients cannot write replicated state bags | see `skills/common/networking.md` -> State Bags |
| `sv_authMaxVariance` | rejects players with no `license` or `steam` identifier when below 5 | `sv_authMinTrust` is a no-op |
| `rcon_password` | unset keeps rcon disabled | if used, long and unique |
| `sv_prometheusBasicAuthUser` and `...Password` | without both, `/perf` answers anyone with tick and thread timings | put the password in a server-only cfg (external) |
| `block_net_game_event "NAME"` | drops one engine net game event | for example `REMOVE_ALL_WEAPONS_EVENT` |

- `SetEntityIgnoreRequestControlFilter(entity, true)` opts one entity out of every `sv_filterRequestControl` mode, so a tow or impound script can keep working under mode 4. Audit scripts that call `NetworkRequestControlOfEntity` on another player's entity before raising the mode.
- `sv_endpointPrivacy` is ignored on current artifacts (endpoints are no longer in any HTTP report). `onesync` is forced on in artifacts built from 2026-08-17 (citizenfx/fivem `19fa3d5`).

## Operator Access

- Run a recent artifact; old ones carry known patched issues.
- The txAdmin port (default `40120`) is firewalled to admin addresses with a strong unique password; keep txAdmin updated.
- `server.cfg` and the secrets file never go into a public repo. A secret committed once is compromised: rotate it first, then purge history.
- A tool that forwards console commands (admin panel, Discord bot, MCP server) is a remote root shell. One command per call (reject `;`, `\r`, `\n`, the console splits on them), a block list (`quit`, `exec`, `add_ace`, `add_principal`, `set`), a protected-resource list for `start`, `stop`, `restart`, `ensure`, a cap on money and items per call, and an audit log of refused calls as well as accepted ones.
- The game database user has grants on the game schema only (no `SUPER`, `FILE`, `GRANT`, never root) and is reachable from the server host or a private network only. A reporting or admin tool gets a SELECT-only user.

## HTTP Handlers

- `SetHttpHandler` publishes an unauthenticated endpoint on the public game port (`http://host:30120/<resource>/...`). Harden it like a public net event: allowlist method and path, bound the body size before parsing, require a server-held token for anything privileged, rate-limit per caller, answer 404 for the rest, and return no stack trace, file path or config value.
- Each endpoint also sits behind a per-IP limiter that blunts floods; it is not authentication.
- Prefer events and exports when they can carry the traffic. Lint rule `http-handler` flags every call so each one is reviewed.

## cfg Gotchas

- Never write `;` in a `.cfg` comment: the console splits commands on `;` before it strips comments, so the rest of the line runs as a command (it printed `No such command` at every boot). Find them with `grep -n ';' *.cfg | grep '#'`.
- `ensure [name]` starts every resource under any folder called `[name]` at any depth, so a generic category can also start cfx-server-data's `[gamemodes]/[maps]` (external, artifact 38781). Keep category names project-unique and do not `ensure` a resource that its `[category]` already starts.
- Convars (`set`, `setr`) and `exec` files are all read before the first resource starts, whatever their order. Keep them on top for people; when a default comes back, look for a wrong name or `exec` path, not for the order.

## Saving Before A Restart

- txAdmin raises `txAdmin:events:scheduledRestart` on every restart warning (`eventData.secondsRemaining`, `translatedMessage`), `txAdmin:events:serverShuttingDown` when a Restart or Stop begins, and `playerKicked` / `playerBanned` with `target`, `author`, `reason`. They are server-local: listen with `AddEventHandler`, never `RegisterNetEvent`.
- `onResourceStop` runs during teardown and cannot yield, so it is not where a reliable save happens. Flush dirty state on the first restart warning while time is left, and keep `playerDropped` and the autosave.

```lua
function ShopServer:OnScheduledRestart(eventData)
    if type(eventData) == "table" and (tonumber(eventData.secondsRemaining) or 0) <= 60 then
        self:FlushAllDirty()
    end
end

AddEventHandler("txAdmin:events:scheduledRestart", function(eventData)
    ShopServer:OnScheduledRestart(eventData)
end)
```

- Only txAdmin's Restart and Stop leave a save window: it kicks everyone and kills the process after `shutdownNoticeDelayMs` (default 5000 ms, range 0-60000). Console `quit`, `kill`, a crash or power loss fire nothing. Time the worst-case full save and set the delay above it.
- Detect an unclean stop on the next boot with a KVP session marker: `running` at start with a heartbeat, `stopping` from `serverShuttingDown` before saving, `clean` only from the save-completion callback. `onResourceStop` never marks the session clean, because a resource restart saves nobody.

## Restarts And Dependents

- FXServer stops every resource whose manifest declares a restarted resource as a dependency, and starting it again does not bring them back (external). House manifests declare no `dependencies`, so nothing cascades, but a dependent that cached an export object keeps calling the old one: restart the dependents too, or save everything and restart the server (`skills/common/runtime.md` -> Dependencies And Exports).

## Pinning And Upgrading

- Pin the game build with `sv_enforceGameBuild` and note the artifact version; an unpinned build changes native behavior and DLC content under you. Server `GetGameBuildNumber()` returns 0: read `GetConvarInt("sv_enforceGameBuild", 0)`.
- An artifact upgrade is a directory swap: unpack into a fresh directory, keep the previous one for rollback, carry over the runtime files the artifact does not ship (TLS certificate and key, monitor token), and check the boot log for known markers before calling it good. Under txAdmin a Restart only respawns the child process; a new artifact needs the parent restarted.

## Tools, txAdmin, Updates

Read from the FiveM source or measured outside this server; not tested here.

- `sv_filterRequestControl` mode 1 waits `sv_filterRequestControlSettleTimer` (default 30000 ms), and `-1` is mode 2 plus a console warning. An entity opted out with `SetEntityIgnoreRequestControlFilter` still cannot be taken from another bucket.
- `sv_master1 ""` marks the server as private but does not take it off the list. Real access control is a list checked in `playerConnecting`; `sets sv_appearAllowlisted true` only shows it, and `sv_lan true` is for development.
- A tool that forwards console commands asks `IsPrincipalAceAllowed("resource.<name>", "command.<cmd>")` first (it is `false` for a command that does not exist) and reads the console output: `Access denied` and `No such command` are failures.
- A tool that reads the database runs in a `READ ONLY` transaction with a time limit and a row limit, and its HTTP endpoint listens on localhost behind a token.
- More txAdmin events, all server-local: `playerWarned`, `whitelistPlayer`, `actionRevoked`, `announcement`, `playerDirectMessage`, `playerHealed` (`target`, `-1` for everybody, and `author`), `scheduledRestartSkipped` (`secondsRemaining`, `temporary`, `author`). `healedPlayer` and `skippedNextScheduledRestart` are the old names.
- A stop by hand without txAdmin gives no save window. Run a save-all command, wait for its line that says finished, then stop. After the first real scheduled restart, check that the data loaded again.
- Reading the session marker at boot: `running` means the process died, `stopping` means the shutdown save never finished. A `stopping` older than about 120 seconds on a server that still runs is a cancelled restart: set it back to `running`.
- txAdmin 8 takes its host settings from the environment variables `TXHOST_DATA_PATH`, `TXHOST_TXA_PORT` and `TXHOST_INTERFACE`. The convars `txDataPath`, `txAdminPort` and `txAdminInterface` are deprecated.
- Swap an artifact only when your own code says that the server is empty. `players.json` is no proof, because any resource can answer in its place.
- After the swap, search the boot log for fixed lines (licence accepted, framework started) and go back to the old folder when one is missing. Remove the ANSI colour codes first, or the search finds nothing. Delete old artifact folders by date, not by name.
- Linux: a `screen` started from a systemd oneshot unit or timer dies with that unit. Give it a unit of its own with `systemd-run --collect -p Type=forking`.
- A `;` inside double quotes is safe in a `.cfg` value; outside quotes it always starts a new command, in a comment too.
- A compiled component added through `components.json` has its own traps: `skills/common/server-components.md`. The stock `chat` resource: `skills/common/chat.md`.
