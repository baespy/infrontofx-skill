# Review and Audit

Lazy senior review means thinking like the person who must get up to fix it when the system breaks, and who wants as little code as possible. The item-by-item checklist is in infrontofx's `checklists/review.md`; this file covers how to review, how to report, auditing a whole folder, the tech debt ledger and receiving reviews from elsewhere

## Reviewing one resource against backup

1. Confirm a backup exists and `git -c core.autocrlf=false diff --no-index --stat <backup> <resource>` is not empty. Without a backup, review the whole resource and say so in the report
2. Read the diff, then the code it touches: callers of every changed method, the other side of every event, JS that calls NUI callbacks, and other resources that call exports (caller search commands are in `references/plan.md`)
3. Run lint, the contract list and method completeness per `references/verify.md`
4. Walk the review checklist in order: authority -> boundaries -> lifecycle -> performance -> style, then always finish with the "Hunting deletable code" section
5. Judge on two separate axes, never merged
   - **Standards axis**: rules in infrontofx `SKILL.md`, the review checklist and lint results
   - **Task axis**: is everything the owner asked done, is anything extra, do contracts and player-visible behavior still match the backup
6. Think at a load of 1,600 players unless the resource is admin-only, and state the assumed load in the report

Every reported item needs a real case (player count, values sent, timing), e.g. "two players press claim at once during await and each gets two rewards". No real case, no finding. Re-read the lines before reporting that the caller exists, the value can really be nil, and the code is really unused. Do not report taste; do not write "consider"

## Hunting deletable code

Ask of every block "can this be deleted" before "how to fix it"

| Found | Do |
| --- | --- |
| Dead things: methods, callbacks or events nobody calls, files the manifest does not load, `Config` keys core does not read, preview or mock modes | grep the whole project including web build files first, then delete |
| One-line wrapper that only forwards an export or event | Write the real call at the call site |
| Rewriting what `1nfx_lib` already has: distance loops, hand-made throttle or lock, event round-trip pairs, own spawn and entity deletion, repeated `PlayerPedId()` in loops, own LRU or heap | `lib.points` `lib.zones` `lib.grid`, `lib.guard`, `lib.callback`, `lib.spawn`, `cache`, `lru` `heap` `ringbuffer` |
| Duplicate loops: several `while true` at the same rhythm, the same NUI data sent from two loops | One central loop with per-topic counters |
| Multi-layer fallbacks, `GetResourceState` checks on providers that must already exist | Keep the single path the server really has |

Summarize the total as `ลดได้ราว -N บรรทัด`

## Review report format

- Three groups: **ต้องแก้** (must fix: bugs, vulnerabilities, item or money duplication, data loss, breaks under real load), **ควรแก้** (should fix: really slow, duplication, code that should not exist, standards violations), **มีก็ดี** (nice to have: slightly faster, shorter code). Omit empty groups
- Item numbers run continuously across groups so the owner can order "แก้ 2, 5" (fix 2, 5) right away
- Every item has `ไฟล์:บรรทัด`, the problem with a real case, the smallest fix (deletion is best) and the consequence if not fixed
- Standards axis and task axis are separate sections
- End with the verdict, the total lines saved and what was not checked

```text
แกนมาตรฐาน
ต้องแก้
1. core/sv_main.lua:88 handler รับ amount จาก client แล้วจ่ายตรง ส่ง 999999 มาได้เงินเท่านั้น
   แก้: lib.guard.toAmount และตรวจยอดฝั่ง server / ถ้าไม่แก้: ปั๊มเงินได้
ควรแก้
2. core/cl_main.lua:40 while true กับ Wait(0) วัดระยะ 30 จุดทุกเฟรมแม้อยู่ไกล
   แก้: lib.points / ถ้าไม่แก้: กิน CPU ของทุก client ตลอดเวลา
แกนโจทย์
ไม่มีข้อค้นพบ สัญญาเท่า backup
ผลตัดสิน: แก้ข้อ 1 ก่อน
ลดได้ราว -40 บรรทัด
ยังไม่ได้ตรวจ: html/ ที่เป็นไฟล์ build
```

After review, items that are bugs, vulnerabilities or perf may be fixed without asking whatever group they are in (one resource at a time, back up first), then reported with evidence per `references/verify.md`. Items that change a contract or what players see wait for the owner's decision. The rest wait for an order like "แก้ 2, 5", unless the job is already a rewrite or optimize

## Auditing a whole folder

For large folders such as `resources/[resources]/[1nfx]`. Skip resources with `.fxap` files (escrow) or obfuscated ones; never open, unpack or edit them

```powershell
$pack = "<project>\.claude\skills\infrontofx"
$root = "<project>\resources\[resources]\[1nfx]"
$res = Get-ChildItem -LiteralPath $root -Directory | Where-Object { -not (Test-Path -LiteralPath (Join-Path $_.FullName ".fxap")) }
$lua = $res | ForEach-Object { Get-ChildItem -LiteralPath $_.FullName -Recurse -File -Filter *.lua } | Where-Object { $_.FullName -notmatch '\\(node_modules|stream|dist)\\' }
$show = { "{0}:{1}  {2}" -f $_.Path.Substring($root.Length + 1), $_.LineNumber, $_.Line.Trim() }
```

**1. Lint them all**: one summary line per resource, then count the most frequent rules

```powershell
$res | ForEach-Object { "{0,-28} {1}" -f $_.Name, (node "$pack\scripts\lint-resource.mjs" $_.FullName | Select-Object -Last 1) }
node "$pack\scripts\lint-resource.mjs" @($res.FullName) | Select-String -Pattern '\[(error|warn)\] ([\w-]+)' | ForEach-Object { $_.Matches[0].Groups[1].Value + " " + $_.Matches[0].Groups[2].Value } | Group-Object | Sort-Object Count -Descending | ForEach-Object { "{0,5} {1}" -f $_.Count, $_.Name }
```

**2. Search for risk spots lint does not fully catch**

| Block | Look for | Why it matters at 1,600 players | Helping lint rule |
| --- | --- | --- | --- |
| A | `Wait(0)` while idle | Burns every client's CPU all the time | `wait-zero` |
| B | `TriggerClientEvent` to `-1` in a loop or timer | Messages multiply by player count every round | `broadcast-in-loop`, `latent-broadcast` |
| C | DB query in a loop | await per row or per player; server stalls in bursts | none |
| D | `[src]` table without `playerDropped` | Memory grows without end; reused ids get the old player's values | `player-table-leak` |
| E | Server handler receiving values like price, amount, reward, coords | Item duping, money pumping, warping if the server does not check itself | `client-identity`, `client-economy`, `give-client-value`, `unvalidated-payload`, `source-after-yield`, `command-no-permission`, `net-event-lifecycle` |
| F | `FC` table and file-level constants | Violates the standard, extra wrapper layers | `no-fc`, `no-config-function`, `no-file-constant` |

```powershell
"A"; $lua | Select-String -Pattern '\bWait\(\s*0\s*\)' | Group-Object { $_.Path.Substring($root.Length + 1).Split('\')[0] } | Sort-Object Count -Descending | ForEach-Object { "{0,5} {1}" -f $_.Count, $_.Name }
"B"; $lua | Select-String -Pattern 'TriggerClientEvent\s*\([^,]+,\s*-1' -Context 12, 0 | Where-Object { $_.Context.PreContext -match '\b(while|for|SetInterval|CreateThread|SetTimeout)\b' } | ForEach-Object $show
"C"; $lua | Select-String -Pattern 'MySQL\.\w+|oxmysql' -Context 8, 0 | Where-Object { $_.Context.PreContext -match '^\s*(for|while)\b' } | ForEach-Object $show
"D"; $res | Where-Object { $f = Get-ChildItem -LiteralPath $_.FullName -Recurse -File -Filter *.lua; ($f | Select-String -Pattern '\[\s*(src|source|playerId)\s*\]\s*=' -List) -and -not ($f | Select-String -SimpleMatch "playerDropped" -List) } | ForEach-Object Name
"E"; $lua | Where-Object Name -like "sv_*" | Select-String -Pattern '(RegisterNetEvent|lib\.callback\.register)\s*\([^,]+,\s*function\s*\([^)]*\b(price|cost|amount|reward|money|count|coords)\b' | ForEach-Object $show
"F"; $lua | Select-String -Pattern '\bFC\b|^local [A-Z][A-Z0-9_]* = ' -CaseSensitive | ForEach-Object $show
```

`Select-String` is case-insensitive by default, so block F needs `-CaseSensitive`, otherwise it also matches `local scriptname =`

**3. Confirm every spot**: search results can over-match (loop closed before the query, amount the server already checks). Open and read the real line for each, and add a real case per the review rules before counting it as a finding

**4. Report as one table**, most severe first, no more than 20 rows per resource, the rest summarized as a count. Severity order: vulnerability, item or money duplication, data loss > crash or stutter under many players > wrong in some cases > idle CPU waste > standards violation or deletable

```text
| # | ระดับ | resource | ไฟล์:บรรทัด | ปัญหา (กรณีจริง) | ที่ 1,600 คน | แก้ |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | ต้องแก้ | <resource> | core/sv_main.lua:96 | deposit รับ amount จาก client ไม่ตรวจยอดในตัว | ปั๊มเงินได้ทุกคน | lib.guard.toAmount และตรวจยอดฝั่ง server |
| 2 | ต้องแก้ | <resource> | core/sv_state.lua:210 | ส่งถึง -1 ทุกครั้งที่จำนวนคนในโซนเปลี่ยน | 1,600 ข้อความต่อครั้ง | ส่งเฉพาะคนในโซน |
```

**5. Fix in table order**, one resource at a time per `references/plan.md`, backing up each first

## Full audit with unit ledger and verdicts

Use when the owner orders "audit", "ตรวจความปลอดภัยทั้ง resource" (security check of the whole resource), or before giving a resource to others. For a normal review the checklist and template above are enough; these steps are not needed. Field and severity details are in `references/audit-findings-schema.md`

1. **Scope**: state the resource, sides checked, framework, DB and NUI involved. Write parts not opened as "ไม่ได้ตรวจ" (not checked), never "สะอาด" (clean)
2. **Unit ledger**: run `node scripts/audit-tools.mjs ledger <resource> --out <project>\_dev\<YYYY-MM-DD>\<resource>\ledger.json` (kept outside the resource folder). It lists net events, callbacks, NUI callbacks, commands, exports, `SetHttpHandler`, SQL, state bag handlers, built-in client events and XSS sinks with `ไฟล์:บรรทัด`. It deliberately over-includes. The ledger is the evidence of coverage: close a unit only after reading from handler to sink, and add units yourself for what the scan cannot see (string-concatenated event names, indirect calls)
3. **Work units until each has a verdict**: start with the units reachable by the least trusted people, then units holding valuables (money, items, cross-player data, admin commands), then the rest. Answer one by one: does the server decide price, quantity, target, permission itself; does it check type, range, NaN, length, table depth, and save `src` before yield; throttle, lock, distance, logging; cleanup on `playerDropped` and `onResourceStop`; Wait(0), per-tick scans, broadcast to `-1`, SQL in loops
4. **Disprove every item before accepting**: re-read the path from the start trying to refute it: is there an entry point a player can really call, every intermediate step and a real sink; do native names match the build. An item seen by only one pair of eyes is not yet a finding. If using agents to refute, no more than 1-2 per the pack's rule, and one that did not find that item
5. **Three verdicts**: `confirmed` has a complete path and clear impact, the only kind with a severity; `needs_validation` has source evidence but hinges on a fact the source cannot tell (behavior on a real FXServer, convar, ACE, version): state what is missing and how to check, no severity; `rejected` is proven false, kept to prevent re-reporting. Items needing a real run are tried on a private test server with fake accounts, never on the live server
6. **Severity**: likelihood times proven impact, never beyond the observed impact: critical = anyone gets unlimited money or items, runs SQL or admin commands with no gate; high = a player defeats the only gate that matters (bypass permission, steal items across players, XSS that fires others' NUI callbacks, remotely crash the server); medium = real boundary violation with narrow impact; low = leak of non-secret data, or real CPU waste without security impact; topics that are just better practice with no attack path are written as notes, not findings
7. **Report**: write `findings.json` per the structure in `references/audit-findings-schema.md`, then pass `node scripts/audit-tools.mjs validate findings.json` before writing prose. Report in Thai using the template above, but sorted by verdict then severity, closing with ledger numbers (ปิดแล้ว/ติดข้อสงสัย/ติดค้าง/ข้าม: closed / in doubt / pending / skipped). Zero confirmed findings is acceptable: state the scope and what could not be proven; never pad with low items to look thorough

Audit accuracy tests are in `tests/audit/` (resources with planted bugs plus decoys, with an answer key). Before trusting a new audit method or rule, copy a case out of the set, audit it, then run `node scripts/audit-tools.mjs score <findings.json> tests/audit/EXPECTATIONS.json shop_planted`. A missed item means the rule or ledger is still weak: fix that, not the answer key

## Tech debt ledger

Intentional shortcuts are recorded as rows in the owner's `PROGRESS.md` under the "หนี้เทคนิค" (tech debt) heading; never write `TODO` or `shortcut:` comments in code

```markdown
## หนี้เทคนิค
| ที่ | ทางลัด | รับได้ถึง | ยกระดับเมื่อ |
| --- | --- | --- | --- |
| <resource>/core/sv_main.lua:Save | เขียน DB ทั้งก้อนทุก 60 วินาที | ราว 300 แถว | เกิน 1,000 แถว หรือ save นานเกิน 50 ms |
```

- Every row needs the "ยกระดับเมื่อ" (upgrade when) field; a row without it is a finding in itself
- Read this ledger before starting every audit; rows that have met their condition become "ต้องแก้" items
- Once paid off, delete the row

## Receiving reviews from elsewhere

When the owner hands over review results from another agent, tool or person

1. Rewrite each item in your own words to confirm understanding; ask only about unclear items
2. Verify technically against real code before accepting: open the line, grep callers, run lint or the test loop
3. Push back with evidence (line, grep output, violated rule) on items that are wrong, violate pack rules or break contracts, e.g. suggestions to add comments, wrappers or abstractions, `dependencies` in the manifest, or re-validation at every layer
4. Before building something to "do it properly" per a review, grep whether anyone uses it; no users, no build
5. Do blocking items first, then easy ones, then complex ones, checking one at a time
6. Answer as `แก้แล้ว: <ข้อ> <หลักฐาน>` or `ไม่แก้: <ข้อ> เพราะ <หลักฐาน>` (fixed: item, evidence / not fixed: item, because evidence). No thanks, no praising the review, and do not accept unverified items
