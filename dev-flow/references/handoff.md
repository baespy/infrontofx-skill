# Handoff

Write a handoff note at session end, before context fills or is compacted, when stopping mid-resource, or when the owner types "สรุปส่งต่อ" or "handoff". The goal is that a new session can continue immediately from the note without reading the old chat

## Where to write

The owner's `PROGRESS.md`, at the `<project>` root outside this pack's repo; create it if missing. Always append, never overwrite, and never write progress into `SKILL.md`

## Template

```markdown
## <YYYY-MM-DD> <หัวข้องาน>

- เปลี่ยน: <ผลที่ผู้เล่นหรือเจ้าของเห็น หนึ่งถึงสามบรรทัด>
- ไฟล์: <resource>/core/sv_main.lua, <resource>/html/js/app.js
- backup: _backup/<YYYY-MM-DD>/<resource>
- ตรวจแล้ว: lint 0 error(s) exit 0, สัญญาเทียบ backup ไม่มี <=, resmon ในโซน <ก่อน> ms -> <หลัง> ms
- ต้องลองในเกม: 1) <การกระทำ> -> <ผลที่ต้องเห็น> 2) ...
- ค้างให้เจ้าของตัดสิน: <คำถาม> แนะนำ: <คำตอบ>
- ตัดสินใจเอง: <อะไร> เพราะ <เหตุผล> ถ้าผิดเสีย <อะไร>
- สถานะ: เสร็จ | ค้างที่ขั้น <n>/<ทั้งหมด> (แก้ <ไฟล์> แล้ว, ยังไม่ได้รัน lint)
- ขั้นถัดไป: <การกระทำเดียวที่ทำได้ทันที> ใช้ <โหมดหรือ skill ที่ต้องเปิด>
```

Rules:

- Point to files; do not copy code into notes
- Real things exact to the character: paths, event and export names, numbers with units, error messages
- Never write secrets, only the file location; no player personal data or server addresses
- Work stopped mid-resource: state clearly which files are edited, which are not, and whether the backup is still the pre-work state
- Checkpoint lines from `references/plan.md` are merged into one list at close
- "ขั้นถัดไป" (next step) must be an immediately doable action, not "continue" or "check again"

## What goes where

| Information | Where |
| --- | --- |
| Progress, per-resource lessons, measurements, tech debt | owner's `PROGRESS.md` |
| Engine, native, exploit or pattern behavior valid on every server | infrontofx's `memory/` |
| New owner orders that are permanent rules | infrontofx's or the relevant sub-skill's `SKILL.md` |
| Project-specific preferences and decisions | the assistant's private memory, never in a public repo |
| secrets, personal data, server addresses | not recorded anywhere |

Write in one place only, never duplicate in two, per the memory rules in infrontofx's `TOOLING.md`

## When to write into infrontofx's memory/

When all three hold:

1. A verified fact, reproducible or owner-confirmed in game, not a suspicion
2. Valid on other FiveM servers too, not tied to this server's resources or data
3. No secrets, people's names or machine paths

Choose the file by topic type:

| Topic | infrontofx file |
| --- | --- |
| native and engine behavior | `memory/native-gotchas.md` |
| vulnerabilities and fixes | `memory/security-exploits.md` |
| reusable patterns | `memory/patterns.md` |
| sourced perf research | `memory/performance-research.md` |

Every entry needs `Date:` and `Game build:` in the format of `memory/README.md` so it can be retired when FXServer or game build changes. The game build value is `sv_enforceGameBuild` in `server.cfg`; if unset, write that it is the default together with the FXServer version
