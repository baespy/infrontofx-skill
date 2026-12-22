# Review

Look first, read code second. Change nothing until the owner asks for the fix.

## Steps

1. Write a scenario for the screen and take the sheet. If the page cannot run alone, say so and ask for screenshots from the game.
2. Before reading the code, write down what the eye lands on in the first second, and whether that is the point of the screen.
3. Walk the main task with the mouse: how many clicks, what is unclear, what happens when it fails.
4. Run `ui-scan.mjs`, then read the page code for rebuilds on click, timers after close and unanswered callbacks.
5. Score, list findings, name what is good so that it survives the fix.

## Score

0 to 4 for each. 0 = broken, 1 = hurts, 2 = works with friction, 3 = good, 4 = nothing to add. Give 4 rarely.

| Question | Look at |
| --- | --- |
| Is the state of the system visible? | loading, busy, result, selected |
| Does it speak the player's words? | labels, units, Thai |
| Can the player get out and undo? | ESC, cancel, back, remove from cart |
| Does it behave like the other `1nfx_*` screens, and look like itself? | ESC, button order, wording; a look that fits this page |
| Does it prevent mistakes? | disabled with a reason, limits, confirm on loss |
| Can the player recognise instead of remember? | icons with names, totals, owned money |
| Is it quick for someone who does this daily? | clicks, keys, last choice kept |
| Is it focused? | one lead element, nothing repeated |
| Do errors help? | what happened, what to do |
| Is it readable over the game? | bright, night, 720p, ultrawide |

## Severity

| Level | Meaning | Example |
| --- | --- | --- |
| P0 | cannot finish the task, or the mouse gets stuck | button off screen on 720p, focus never released |
| P1 | many players will fail or be misled | buy enabled without money, price unreadable at noon |
| P2 | friction | list jumps to the top on every click |
| P3 | finish | uneven spacing, two radii |

## Report

Thai, in this order: total out of 40 and one sentence of verdict; what works; findings by severity, each with where, what the player experiences, and the fix; at most 3 suggestions of what to do first; ตรวจแล้ว and ต้องลองในเกม. A finding without a screenshot, a line number or a repeatable step is a guess and is left out.
