# Memory

Confirmed engine quirks, exploit classes, and reusable patterns discovered while building resources.

## Files

- `memory/native-gotchas.md` - native return types, subtype quirks, crash triggers.
- `memory/security-exploits.md` - exploit classes and fixes.
- `memory/patterns.md` - reusable implementation patterns.
- `memory/performance-research.md` - sourced ESX inventory, network, and oxmysql findings; client-only evidence limits.
- `memory/engine-limits.md` - rate limiters and kick messages, OneSync cadence, culling, build list, scheduler facts (each marked local or external).
- `memory/common-errors.md` - recurring error messages and mistakes with the fix.

## Adding An Entry

Every entry needs `Date:` and `Game build:` so stale workarounds can be retired when FXServer updates:

```markdown
### Short title

- Date: 2026-10-18
- Game build: 3258
- Symptom: what went wrong
- Cause: why
- Fix: exact code or rule
```

Provenance: an entry imported from a public repo says so in its `Game build:` or note line and stays unverified until it is reproduced here. Credits for imported material are in `references/credits.md`.
