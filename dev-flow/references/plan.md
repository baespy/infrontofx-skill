# Plan

Use when work touches several files or resources, when rewriting a large resource, or building a new system from a spec. A single-spot fix needs no plan

## Find callers before planning

The resource name is in every event name (`scriptname .. ":SV:x"`) and every export call from elsewhere, so searching that one name finds nearly all callers

```powershell
$name = "<resource>"
Get-ChildItem -LiteralPath "<project>\resources" -Recurse -File |
    Where-Object { $_.Extension -in ".lua", ".js", ".html", ".json", ".cfg" -and $_.FullName -notlike "*\node_modules\*" } |
    Select-String -SimpleMatch $name |
    Where-Object { $_.Path -notlike "*\$name\*" } |
    ForEach-Object { "{0}:{1}: {2}" -f $_.Path, $_.LineNumber, $_.Line.Trim() }
Select-String -LiteralPath "<project>\server.cfg" -SimpleMatch $name
```

Then run the "contract list" block in `references/verify.md` in one-sided form on the folder before editing; the result is the plan's "สัญญาที่คง" (contracts kept) section

## Plan per resource

Choose the edit level from the Choose table in infrontofx's `SKILL.md` (full version is the Edit levels section in infrontofx's `references/house-standard.md`). Resources with `.fxap` (escrow) or obfuscated: touch neither files nor manifest

```text
resource: <resource>
ระดับ: เขียน core ใหม่ | ย้ายเข้า method + optimize จุดที่วัดแล้วช้า | แก้บั๊กจุดเดียว
backup: _backup/<YYYY-MM-DD>/<resource>
ไฟล์:
  core/sv_main.lua   รวม while true สามตัวเป็น loop กลางตัวเดียว
  core/cl_main.lua   loop วัดระยะ -> lib.points
  config/config.lua  ไม่แตะ
สัญญาที่คง: event <n>, export <n>, callback <n>, command <n>, NUI action <n>, ตาราง <n>
ผู้เรียกภายนอก: <resource อื่น>/core/cl_main.lua:<บรรทัด> exports["<resource>"]:<ชื่อ>
ขั้น:
  1. สำรอง -> ตรวจ: จำนวนไฟล์ใน backup เท่าต้นฉบับ
  2. รวม loop ฝั่ง server -> ตรวจ: เหลือ while true ตัวเดียวใน core/sv_*.lua และ lint 0 error(s)
  3. <ขั้น> -> ตรวจ: <เงื่อนไขที่ล้มได้>
ทดสอบ: ในเครื่อง lint, สัญญา, method ครบ / ในเกม ตามเช็กลิสต์ใน references/verify.md
วัด: resmon 1 ในโซนและนอกโซน อย่างละ 60 วินาที ก่อนและหลัง
```

## Good steps

- One topic per step, self-contained, revertible from backup
- Every step has a `ตรวจ:` (check) that actually fails if the work is wrong
- No "TBD", "handle edge cases" or "make it better" lines; state the real case or value

| Step | Check |
| --- | --- |
| Back up | backup `@(Get-ChildItem -LiteralPath <โฟลเดอร์> -Recurse -File).Count` equals the original's |
| Move `FC` into core | lint has no remaining `no-fc` or `no-config-function` |
| Remove file-level constants and helpers | lint has no remaining `no-file-constant` or `no-local-function` |
| distance loop -> `lib.points` | lint has no `wait-zero` in that file; out-of-zone resmon goes under "ต้องลองในเกม" |
| broadcast only to viewers | no `TriggerClientEvent` to `-1` left in timers or loops |
| Finish resource | lint `0 error(s)` and exit 0, contract list vs backup has no `<=` lines, all called methods are defined |

## Executing the plan

1. Do all steps continuously without stopping to ask between steps or resources, except in the "Stop and ask only when" cases in the Hard rules of dev-flow's SKILL.md
2. After each step run its checker immediately; move on only once it passes
3. After an important step note a one-line checkpoint in `PROGRESS.md`, e.g. `<resource>: ขั้น 3/6 เสร็จ (backup _backup/<YYYY-MM-DD>/<resource>, lint 0 error)` (step 3/6 done)
4. After context compaction or a new session, trust `PROGRESS.md` over memory; do not redo steps noted as done
5. If a check fails, fix within that step; if still failing after three fixes, use the three-attempts rule in `references/debug.md`
6. If the plan proves wrong midway, fix the plan, note `ตัดสินใจเอง:` (self-decided) with what changed and why, then continue
7. Write long output (whole-folder lint, Blender logs) to `<project>/_dev/<YYYY-MM-DD>/logs/` and read only the file's tail
8. No more than 2 search-helper agents at once; never let two agents edit the same file, and verify agent results yourself before trusting
9. One resource must be fully verified and recorded in `PROGRESS.md` before opening the next

## Test plan

Every plan has three parts:

- **Local checks**: lint, contract list vs backup, method completeness, and Blender checkers when there is asset work
- **ต้องลองในเกม** (needs in-game test): pick items from the checklist in `references/verify.md` that fit the job, with the expected result for each
- **Measurement scenario** for perf work: player count, standing spot, actions, duration; use the same set before and after
