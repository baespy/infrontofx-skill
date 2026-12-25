# Verify

Never say done, passed, fixed or faster without fresh evidence from this round. Fresh evidence is the output of a command run after the last edit to that resource; results from before the edit do not count. Another agent's report is only a claim; open the file and run the checker yourself

## Five steps before claiming

1. Pick the command that proves what you will say (next table)
2. Rerun it after the last edit
3. Read all output and the exit code, not just the last line
4. Compare with what you will say; if it does not match, keep fixing or report what you actually see
5. Claim with numbers, e.g. `lint 0 error(s), 2 warning(s)`

Words that cannot substitute for evidence: น่าจะ (probably), ควรจะได้ (should work), ดูเหมือน (seems), เรียบร้อย (all good)

## Claims and required evidence

| You will say | You need |
| --- | --- |
| lint passed | Last line `0 error(s), ...` and exit 0; read every warning, fix or explain it |
| No comments, blocks and brackets balanced, no `FC` and no file-level constants | lint shows no `no-comments`, `unbalanced-blocks`, `unbalanced-brackets`, `no-fc`, `no-local-function`, `no-file-constant` (lint counts keywords after stripping strings and comments; never count yourself with plain grep) |
| All original contracts intact | Contract list block has no `<=` lines, or every such line is explained in the report |
| All methods present | The called-but-undefined method block shows no names belonging to this module |
| All debug removed | The temporary print tag search from `references/debug.md` finds nothing |
| Bug gone | The test loop in `references/debug.md` shows no symptom and the original error line no longer appears |
| Skill valid | infrontofx's `scripts/validate-skill.mjs` prints `infrontofx validation passed.` |
| Prop passed | `RESULT fail=0 warn=0` for every file from `prop-forge/scripts/blender/validate_prop.py` |
| Smooth sculpt passed | `sculpt-forge/scripts/blender/validate_sculpt.py` reports fail=0 per the criteria in sculpt-forge's SKILL.md |
| Map passed | `MAP_INSPECT_PASS fail=0` from `map-forge/scripts/blender/inspect_map.py` |
| Faster, lighter | Before and after numbers from the same scenario, per the "Measure before and after" section |
| Works in game | The owner reports the result themselves; until then write "ต้องลองในเกม" (needs in-game test) |

Eevee or Cycles preview images are not proof it is right in game

## Check commands

Set up once per PowerShell window:

```powershell
$pack = "<project>\.claude\skills\infrontofx"
$old = "<project>\_backup\<YYYY-MM-DD>\<resource>"
$new = "<project>\resources\[resources]\[1nfx]\<resource>"
```

`$pack` is the folder where the infrontofx set is actually installed. On machines without node on PATH, prepend a portable node folder first, e.g. `$env:Path = "<project>\.tools\node;" + $env:Path`. Paths with `[ ]` must always use `-LiteralPath`

**lint**

```powershell
node "$pack\scripts\lint-resource.mjs" $new
"exit=$LASTEXITCODE"
```

**Changed files**: git exits 1 when the two folders differ; this is normal, not an error

```powershell
git -c core.autocrlf=false diff --no-index --stat $old $new
```

**Contract list**: compare backup with new. `<=` means present in backup but now missing; there must be none, or every line explained. `=>` means newly added; check it is intended. The `events` group covers `RegisterNetEvent`, `AddEventHandler`, `RegisterNUICallback`, `lib.callback.register`, `RegisterCommand` and `exports(`; the other groups are NUI `action`, DB tables and `Config` keys core reads

```powershell
$list = {
    param($dir, $rx)
    Get-ChildItem -LiteralPath $dir -Recurse -File -Filter *.lua |
        ForEach-Object { [regex]::Matches([IO.File]::ReadAllText($_.FullName), $rx) } |
        ForEach-Object { (($_.Groups[1].Value + " " + $_.Groups[2].Value) -replace "\s+", " ").Trim() } |
        Sort-Object -Unique
}
$checks = [ordered]@{
    events = '(RegisterNetEvent|AddEventHandler|RegisterNUICallback|lib\.callback\.register|RegisterCommand|exports)\s*\(\s*([^,)]+)'
    nui = '(action)\s*=\s*("[^"]+")'
    sql = '(?i)\b(FROM|INTO|UPDATE|JOIN)\s+`?(\w+)'
    config = '()(Config(?:\.\w+)+)'
}
foreach ($label in $checks.Keys) {
    "=== $label"
    Compare-Object @(& $list $old $checks[$label]) @(& $list $new $checks[$label]) |
        ForEach-Object { "{0} {1}" -f $_.SideIndicator, $_.InputObject }
}
```

To view one side only (when planning, before editing), declare `$list` and `$checks` from the block above first, then run `foreach ($label in $checks.Keys) { "=== $label"; & $list $new $checks[$label] }`

grep version in Git Bash for the `events` group (`<` = only in backup, `>` = only in new):

```bash
rx='(RegisterNetEvent|AddEventHandler|RegisterNUICallback|lib\.callback\.register|RegisterCommand|exports)[[:space:]]*\([[:space:]]*[^,)]+'
diff <(grep -rhoE --include='*.lua' "$rx" "<backup>" | tr -s ' ' | sort -u) <(grep -rhoE --include='*.lua' "$rx" "<resource>" | tr -s ' ' | sort -u)
```

**Methods called but not defined**: a listed name may be a method of another table (e.g. `GlobalState:set`); open and check before concluding

```powershell
$code = (Get-ChildItem -LiteralPath $new -Recurse -File -Filter *.lua | ForEach-Object { [IO.File]::ReadAllText($_.FullName) }) -join "`n"
$defined = [regex]::Matches($code, 'function\s+[\w.]+[:.](\w+)\s*\(|(\w+)\s*=\s*function\s*\(\s*self\b') | ForEach-Object { $_.Groups[1].Value + $_.Groups[2].Value } | Sort-Object -Unique
[regex]::Matches($code, '(?:\bself|\b[A-Z]\w*):(\w+)\s*\(') | ForEach-Object { $_.Groups[1].Value } | Sort-Object -Unique | Where-Object { $_ -notin $defined }
```

**Skill set**: after editing any file in the infrontofx set

```powershell
node "$pack\scripts\validate-skill.mjs"
```

**Forge assets**: `<blender>` is the `blender.exe` version that forge specifies

```powershell
& "<blender>" -b --factory-startup -P "$pack\prop-forge\scripts\blender\validate_prop.py" -- --blend "<ไฟล์ .blend หรือโฟลเดอร์>"
& "<blender>" -b -P "$pack\map-forge\scripts\blender\inspect_map.py" -- --dir "<โฟลเดอร์ stream>"
```

`validate_sculpt.py` uses the command and criteria in sculpt-forge's SKILL.md

## Measure before and after

- Always measure before editing, with the same scenario both rounds: player count, standing spot, features open, duration and method
- Look at spikes, not only averages. There are no fixed ms thresholds; use measurements to set that resource's budget (infrontofx's `skills/common/performance.md`)
- Keep each kind of number separate; never merge into one score

| Item | Before | After | How measured |
| --- | --- | --- | --- |
| client ms idle and in use | | | `resmon 1`, 60 seconds each |
| Max spike | | | `profiler record 500` then `profiler view` |
| Network messages per second | | | Count from code: times per second × recipients |
| DB queries per minute | | | Count from code or oxmysql log |
| NUI messages per second | | | NUI devtools |

If it cannot be measured locally because real players are needed, give numbers computed from code, say they are computed, and move real measurement into "ต้องลองในเกม"

## In-game test checklist

Send the owner only the items relevant to the job, one action per item with the expected result

1. server console: `refresh` then `ensure <resource>`, no `SCRIPT ERROR` allowed
2. Join, open F8 and leave 60 seconds, no errors allowed
3. Do what this job changed step by step, each step with an expected result
4. `restart <resource>` twice: no duplicate blips, points, props or UI, and the mouse not stuck
5. Two players at once, rapid presses, quitting midway, different routing bucket, out of range: no duplicate items and nothing stuck
6. `resmon 1` idle and in use, note the numbers and send them back
7. Streamed assets: rejoin, view at 2, 10 and 50 meters, walk into them, view at night; swap stream files at txAdmin's next server restart, never while players are on

## Report template

```text
<resource>: <ผลหนึ่งบรรทัด>
backup: _backup/<YYYY-MM-DD>/<resource>
เปลี่ยน:
- <ไฟล์:บรรทัด หรือ method> <เดิม> เป็น <ใหม่> เพราะ <เหตุผลสั้น>
พฤติกรรมที่ผู้เล่นเห็นเปลี่ยน: ไม่มี | <อะไร>
ตรวจแล้ว: lint 0 error(s) exit 0, สัญญาเทียบ backup ไม่มี <=, method ครบ, <ตัวเลขก่อน-หลัง>
ยังไม่ได้ตรวจ: <อะไร และทำไม>
ต้องลองในเกม:
1. <การกระทำ> -> <ผลที่ต้องเห็น>
ตัดสินใจเอง: <อะไร> เพราะ <เหตุผล> ถ้าผิดเสีย <อะไร>
```

Drop empty lines, except "ตรวจแล้ว" (checked) and "ต้องลองในเกม" (needs in-game test), which must always be present

## Proving A Save System

- Proof for a save system: a throwaway server and database on other ports (schema only, never the live data), made-up players with a fixed amount of money and items, trades that neither make nor destroy value, and the process killed in the middle. Passed means that the total is unchanged and no save number went backwards.
- Run that test at the real size and keep its log in a database table, because a committed row survives the kill. 64 players came out clean where 512 duplicated items.
- Server Lua can be tested without FXServer: rewrite `+=` and the backtick hashes (not the backticks inside SQL text), load the real files, replace `Wait` with a scheduler on an artificial clock and `oxmysql` with one that really applies the SQL, then check the end state and not the prints.
