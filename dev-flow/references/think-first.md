# Think First

Use before writing a new system, before rewriting a resource you have not read, and when the request can be read more than one way. Tasks with a complete brief need not go through this file

## Read before asking

1. Read every file of the related resource: `fxmanifest.lua`, config, core and web pages
2. Find callers from outside the resource with the commands in `references/plan.md`, then collect the existing contract list with the commands in `references/verify.md`
3. Open the owner's `PROGRESS.md` and infrontofx's `memory/` to see whether this was already decided
4. Find a [1nfx] resource that already passed the standard and does similar work; use it as the model rather than inventing a new structure

Facts (which file, who calls, what value) you must find yourself; never ask the owner. What players should see is the owner's decision

## When to ask

Ask only about things that really change what gets built and that the request, existing code, `memory/` or `PROGRESS.md` do not state

| Ask | Do not ask, decide by the standard |
| --- | --- |
| Persist in DB or vanish on logout | File names, how core is split into files |
| Who can use it: everyone, which job, or admins | Which parts of `1nfx_lib` to use |
| Everyone sees it, or only people in the same zone or bucket | `Wait` intervals, loop merging, caching |
| Prices, rewards, cooldowns given by neither the request nor existing code | Event names, method names, NUI format |
| Which existing UI's look a new UI follows, when several exist to choose from | Code style and optimization method |

Asking rules:

1. No more than 3 items in one message, numbered
2. Every item has a recommended answer; the owner can reply just "ใช่" (yes) to take all recommendations
3. While waiting, do the parts that do not depend on the answer (back up, read, scaffold, write the clear parts of the spec)
4. Matters not worth asking: write `สมมติ: ...` (assumption), one per line, at the top of the report and continue; the owner can correct in one sentence
5. More than 3 questions only when the owner orders "ถามให้สุด" (ask everything) or "ซักมาเลย" (grill me): ask in rounds, each round asking every question whose dependencies are answered, until nothing needs guessing

```text
1. รางวัลรายวันเก็บลง DB ถาวร หรือหายเมื่อออกเกม? แนะนำ: ถาวร ตาราง <resource>_claims
2. รับได้ทุกคน หรือเฉพาะบาง job? แนะนำ: ทุกคน
3. ประกาศให้ทุกคนเห็นตอนมีคนได้รางวัลใหญ่ไหม? แนะนำ: ไม่ประกาศ แจ้งเฉพาะคนที่ได้
ตอบ "ใช่" = ใช้ที่แนะนำทุกข้อ
```

## Requests readable two ways

Lay out both readings, one line each, with what players would see differently, then state the recommended one. If existing code or `memory/` already decided, follow it and say so in the report without asking

## New system spec

Write it from the request and what you read, without interviewing the owner. Save to `<project>/_dev/<YYYY-MM-DD>/<resource>/spec.md` (not inside the resource folder) and use it as the source for `references/plan.md`

```markdown
# <resource>

หน้าที่: <หนึ่งประโยคที่ผู้เล่นเข้าใจ>

## ผู้ใช้
- ผู้เล่น: ทำอะไร เห็นอะไร
- job หรือแอดมิน: ได้สิทธิ์อะไรเพิ่ม

## server ตัดสิน
| ค่า | ตรวจที่ | กันซ้ำ |
| --- | --- | --- |
| ราคา ของ รางวัล cooldown ระยะ bucket | handler ฝั่ง server ตรงจุดรับ | throttle ต่อ src และ lock ระหว่าง await |

## event และ callback
| ชื่อ | ทิศ | payload | ใครยิง | ความถี่ |
| --- | --- | --- | --- | --- |
| scriptname .. ":SV:claim" | client -> server | { id } | ผู้เล่นกดรับ | ตามคลิก throttle 1 วินาที |
| scriptname .. ":getState" (lib.callback) | ไป-กลับ | {} -> { claimed, nextAt } | เปิดเมนู | หนึ่งครั้งต่อการเปิด |

## export
- ให้: ชื่อ พารามิเตอร์ ค่าที่คืน
- ใช้: <resource>:<export>

## DB
| ตาราง | คอลัมน์ | index | เขียนเมื่อ |
| --- | --- | --- | --- |
หรือ: ไม่ลง DB เก็บใน ServerState และ Player(src).state หายเมื่อออกเกม

## state
- ServerState, PlayerState, key ของ state bag (key เล็ก แยกกัน)

## UI
- สไตล์ 1nfx: คัดลอก theme token ฟอนต์ และเสียงคลิกจาก UI [1nfx] ที่ใช้อยู่จริง ไม่สร้างธีมใหม่
- NUI { action, data }, handshake uiReady, cb ครั้งเดียวทุกทาง, ปิดด้วย ESC, ย่อขยายด้วย --px
- action: open, update, close

## network ที่ 1,600 คน
| ข้อความ | ผู้รับ | ครั้งต่อวินาที | ขนาด | ข้อความต่อวินาทีรวม |
| --- | --- | --- | --- | --- |

## ล้าง
- onResourceStop: points, zones, blips, entity, DUI, NUI focus, text UI
- playerDropped: ทุกตาราง [src]

## ทดสอบในเกม
1. <การกระทำ> -> <ผลที่ต้องเห็น>

## นอกขอบเขต
- <สิ่งที่ไม่ทำรอบนี้>
```

Detailed NUI and DUI rules are in infrontofx's `NUI_DUI.md`

## Network budget at 1,600 players

Compute in numbers before writing: messages per second = times per second × number of recipients

| Pattern | Messages per second |
| --- | --- |
| Send to `-1` every 500 ms | 2 × 1,600 = 3,200 |
| Send only to 40 players in the zone every 500 ms | 2 × 40 = 80 |
| Send only to 40 players in the zone on value change (on average every 5 seconds) | 0.2 × 40 = 8 |

- Send only to players using the feature (UI open, in zone, same bucket) and only on value change; stop sending when nobody watches
- Newcomers get one snapshot, then only changes
- Payloads of several KB use latent events with a set bandwidth per recipient
- State bags use small separate keys; do not cram a big table into one key
- Details are in infrontofx's `skills/common/networking.md` and `skills/common/performance.md`

## Grill yourself silently before starting

Answer from code and grep results, do not ask the owner. Items you cannot answer that change what gets built become one of the three questions

- [ ] Who calls this code, inside and outside the resource
- [ ] What values does the client send; if each can be faked, what does the player gain, and on which line does the server check it
- [ ] Player leaves during await, resource restarts mid-task, two players press at once, rapid presses: what happens in each case
- [ ] At 1,600 players, what does this multiply by (loop × players, query × players, messages × recipients)
- [ ] Does it already exist in `1nfx_lib`, `1nfx_core` or another resource; duplicated systems need a single owner
- [ ] Which state must persist, which may vanish on logout, and does it survive a resource restart
- [ ] What must be cleaned on `onResourceStop` and `playerDropped`
- [ ] If someone writes a program firing every event with arbitrary values nonstop, where does this system break (answer from the event list printed by `node scripts/audit-tools.mjs ledger <resource>`)
- [ ] If the resource or server restarts mid-task, what is left half done, done twice or lost
- [ ] Does every kind of thing the system can create have exits that balance (sources, uses, transfers); if the sums must be equal but cannot be, there is a way to pump
- [ ] Someone calls at 3 AM because this system broke: how would you know (logs with `src` and identifier), and does it shut itself off without losing items
- [ ] Is there a shorter way with the same in-game result
- [ ] What will prove it is done; if you cannot answer, the goal is still unclear, so write the goal first

## Questions That Break A Design

- Ask of a design with entities: the owner is some client and changes in the middle of the action, the entity leaves the scope of the player who started it, and two players are in different buckets. What breaks?
- Ask of every setting: the owner edits only `config/` and `server.cfg`, and starts things in the wrong order. Does it fail with a clear message, or silently?
- A good idea with the check on the wrong side is repaired, not thrown away: the client shows the result early, the server decides. Compare the repaired version with the others.
