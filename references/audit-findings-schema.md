# Audit Findings Schema

Contract for a full audit (the full-audit section of `dev-flow/references/review-audit.md`). A review answered in chat uses the Thai report template there; a full audit also writes `findings.json` so prose and JSON cannot disagree. Check it with `node scripts/audit-tools.mjs validate findings.json`. Method adapted from the an outside source audit notes (`references/credits.md`).

## Verdicts

- `confirmed`: a real boundary failure with a bounded, observed result. The only verdict that carries `severity`, and severity never exceeds the demonstrated impact.
- `needs_validation`: a lead grounded in source but blocked on a fact the review could not settle from the repo (a live FXServer result, a `server.cfg` convar or ACE grant, a framework version). It names the exact blocker and a plan and carries no severity; it is not a low-confidence confirmed bug.
- `rejected`: a candidate disproved during review, kept so the next run does not raise it again without new evidence.

## Fields

| Field | Applies to | Notes |
| --- | --- | --- |
| `fingerprint` | all | stable per root cause across runs and verdicts, `^[A-Za-z0-9][A-Za-z0-9._:/@+-]*$`, no line, severity or run id in it |
| `verdict`, `surface`, `title`, `description`, `evidence` | all | `surface` is one of `net_event`, `builtin_event`, `nui_callback`, `command`, `callback`, `export`, `http_handler`, `sql`, `xss`, `state_bag`, `other` |
| `trace` | all | ordered steps `{ kind, file, line, note? }`, `kind` is `entrypoint`, `propagation` or `sink`; a multi-step trace starts at `entrypoint` and ends at `sink`; `file` is relative to the resource, never absolute |
| `root_cause`, `intended_behavior`, `conditions` (non-empty array), `abuse`, `remediation`, `severity`, `confidence` | `confirmed` | `abuse` is the concrete exploit: who triggers it, with what payload, what they gain; `remediation` is the smallest server-side fix; `confidence` is `high`, `medium` or `low` |
| `claimed_root_cause`, `blockers` (non-empty array), `validation_plan` (object with `local` and/or `live_test_server`) | `needs_validation` | no `severity`, `confidence`, `remediation` or `abuse` |
| `claimed_root_cause`, `reason` | `rejected` | `reason` is the source or visible control that disproves it |

## Severity rubric

Severity is likelihood times impact, never distance from a checklist.

| Level | Meaning on this server |
| --- | --- |
| critical | any client gets unbounded money or items, runs arbitrary SQL, executes code on the server, or runs admin or console actions with no real gate |
| high | a client fully defeats one control that has real stakes: job or ownership bypass on a valuable action, cross-player inventory or money theft, stored NUI XSS that drives another player's callbacks, an unauthenticated remote crash |
| medium | a real boundary violation with a narrow blast radius or uncommon preconditions (one player griefing one entity, a leak limited to non-secret state) |
| low | disclosure of non-secret internals, or an effect needing sustained effort for minimal gain; a measured hot path that costs CPU without a security effect |
| informational | a confirmed but minimal observation, useful mainly as a step inside a larger finding |

The high or medium line: does the demonstrated result fully defeat a control for an action with real consequences, or only weaken it? If you cannot state the concrete gain to the attacker, the severity is lower than it feels.

## What stays out of `confirmed`

- A missing best practice with no reachable boundary violation is a hardening note.
- A gap that another layer already stops is a hardening note.
- A guessed `server.cfg`, proxy, framework version or deployment behavior is `needs_validation` with the missing fact named.
- An effect confined to the attacker's own game is not a cross-boundary finding; the server is the boundary.
- XSS is judged by where the string comes from: a value only the viewing player sets and sees is self-XSS (hardening note); a value another player can influence (names, chat, labels) reaching `innerHTML`, `v-html` or `{@html}` is cross-player XSS, high when it can drive the victim's NUI callbacks.
- Zero confirmed findings is a valid result. State the coverage and the validation limits; never add lows to fill the page.

## Ledger, validator, evals

- `node scripts/audit-tools.mjs ledger <resource> [--out ledger.json]` lists every untrusted boundary with `file:line`: net events, callbacks, NUI callbacks, commands, exports, `SetHttpHandler`, SQL calls, state bag handlers, built-in client events and XSS sinks. It is a lexical pass that over-reports on purpose; the ledger is the coverage claim, so close a unit only after reading its handler to the sink and add a unit for any boundary the scan missed (a dynamic event name, an indirect dispatch).
- Planted-bug evals live in `tests/audit/`: `cases/<name>/` is a resource with defects and decoys (correct code that looks risky), `EXPECTATIONS.json` is the answer key, `node scripts/audit-tools.mjs score <findings.json> <EXPECTATIONS.json> <case>` prints recall, severity below the minimum, decoy hits and extras. Copy the case folder out of the pack before auditing it so the auditor cannot read the key. A missed defect means a rule or the ledger is weak: fix that, not the key. `node scripts/test-pack.mjs` also checks that the linter catches each planted defect that has a `lint_rule` and stays quiet on the decoys.
- A source-only audit cannot prove most FiveM findings; that is what `needs_validation` is for. Runtime proof happens on a private test server with dummy accounts, never on the live server and never with real player data, and stops at the first boundary result.
