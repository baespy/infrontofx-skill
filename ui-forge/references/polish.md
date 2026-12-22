# Polish

Refine an existing screen without redesigning it: its own look stays. Work through the passes in order, because each one changes what the next one needs. Take a sheet before the first pass and after the last one, and compare.

## Passes

| # | Pass | Do |
| --- | --- | --- |
| 1 | Remove | labels that repeat the value, icons beside every heading, cards inside cards, dividers next to a background step, badges nobody acts on |
| 2 | Space | 4 grid, tighter inside groups, wider between them, equal edges, one left line per column |
| 3 | Hierarchy | one lead element, one primary button, the rest one step quieter |
| 4 | Type | three roles, line height 1.35+ for Thai, 1.5 for paragraphs, tabular numbers, no letter-spacing on Thai |
| 5 | Colour | the page's own tokens only; count the marks and keep the ones that mean something |
| 6 | Copy | table below |
| 7 | States | every state from `references/screens.md` present and drawn |
| 8 | Details | nested radius, optical centring of icons, text baseline in rows, hit area 24+ (32+ for the main action), clipped shadows |
| 9 | Motion | `references/motion.md`; remove motion that explains nothing |
| 10 | Proof | scan, sheet, before and after |

One word from the owner (quieter, bolder, distill, typeset, harden, ...) has its own playbook: `references/playbooks.md`.

## Signs of generic design

They are faults only when the page's direction does not call for them. `ui-scan.mjs` finds the ones marked *. The others need eyes on the sheet.

| Sign | Instead |
| --- | --- |
| Purple to blue gradient *, gradient text * | a palette taken from what the page is about, plain text colour |
| Coloured glow around cards * | one background step |
| Stripe down the side of every card | stripe only on the active one |
| Three equal cards in a row with icon, title, sentence | a list, or one large and two small when they really differ |
| Big number with a tiny caption, repeated four times | the one number that matters, the rest in a row |
| Everything centred | left-aligned text, right-aligned numbers |
| Emoji as icons * | one SVG icon set |
| Filler such as "Welcome back", "Manage your items with ease" * | delete it, the title is enough |
| Every element fades up on open | the panel moves, up to 8 rows follow |
| Hover lifts every card, clickable or not | hover only on clickable parts |
| Same radius on everything | radius by size and nesting |
| Decorative grid, noise, blobs | nothing, or the real item or map image |

## Copy

| Rule | Bad | Good |
| --- | --- | --- |
| Button says the verb | ตกลง, `OK` | ซื้อ, จ่าย $350, `BUY` |
| Say what is missing | ทำรายการไม่สำเร็จ | เงินสดไม่พอ ขาดอีก $350 |
| Empty says the next step | ไม่มีข้อมูล | ยังไม่มีรถในอู่นี้ นำรถมาจอดได้ที่จุดสีแดง |
| One word per idea | ซื้อ / สั่งซื้อ / ชำระ | pick one and keep it |
| No blame, no exclamation | คุณกรอกผิด! | ใส่ได้ 1 ถึง 50 |
| Numbers carry units | 20 | 20 วินาที |

Player text that lives in `Config.Text` is changed there, not in the page.
