# Extras

Three small jobs that also save tokens. Each runs only when the owner asks for it; the reply mode does not have to be on. Nothing here sends text to another service.

## Short review ("รีวิวสั้น")

One line per finding, worst first, no introduction and no praise:

`<file>:<line> <บั๊ก|เสี่ยง|ช้า|จุกจิก> <ปัญหา> -> <วิธีแก้>`

- Security findings, and anything that can lose items or money, get full sentences.
- Nothing found: one line that says so and what was checked.

## Short commit message ("เขียน commit")

- `type: what changed`, imperative, 50 characters if possible, 72 at most, no full stop.
- A body only when the reason is not visible in the diff: migration, changed contract, data risk.
- No secrets, player names or server address. Write the message; commit only when told to.

## Shrink an instruction file ("ย่อไฟล์ <path>")

For files that load every session (`CLAUDE.md`, `memory/*.md`, notes). Never for code, config, SQL, or a file that holds secrets.

1. Copy the original to `<project>/_backup/<YYYY-MM-DD>/`.
2. Rewrite as short English statements. Merge repeats, drop history and reasons nobody acts on. Keep Thai trigger words and Thai text that players or the owner read.
3. Keep byte for byte: code blocks, inline code, paths, commands, URLs, numbers with units, names, dates, headings other files point to.
4. Compare with the backup: every number, path and "never / only / unless" is still there. Anything missing goes back in.
5. Report size before and after, and where the backup is.
