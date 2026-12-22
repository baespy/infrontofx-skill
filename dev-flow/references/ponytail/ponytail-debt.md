# Ponytail Debt

Adapted for FiveM from [DietrichGebert/ponytail](https://github.com/DietrichGebert/ponytail), MIT, Copyright (c) 2026 DietrichGebert. Where it conflicts with the pack's SKILL.md, SKILL.md wins.

List every `shortcut:` line as a debt ledger. One-shot report, changes nothing.

Every deliberate ponytail shortcut is recorded as a `shortcut:` line naming
its ceiling and upgrade path. Code has no comments, so the lines live in
`PROGRESS.md`. This collects them into one ledger so a deferral
can't quietly become permanent.

## Scan

Search the work logs, skipping `_backup`:

`grep -rnE "shortcut:" --include=PROGRESS.md --exclude-dir=_backup .`

If the user names their own marker word (`TODO`), grep for that word instead.

Each hit is one ledger row. Skip hits that are not a deferral, like a note
about a keyboard shortcut.

## Output

One row per marker, grouped by file:

`<resource or file>, <what was simplified>. ceiling: <the limit named>. upgrade: <the trigger to revisit>.`

The convention is `shortcut: <ceiling>, <upgrade path>`, so pull the ceiling
and the trigger straight from the line.

Flag the rot risk: any marker line that names no upgrade path or
trigger gets a `no-trigger` tag, those are the ones that silently rot.

End with `<N> markers, <M> with no trigger.` Nothing found: `No shortcut debt. Clean ledger.`

## Boundaries

Reads and reports only, changes nothing. To persist it, ask and it writes the
ledger to a file (e.g. `PONYTAIL-DEBT.md`). One-shot.
