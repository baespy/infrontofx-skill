# caveman-review

Adapted for FiveM from [JuliusBrussee/caveman](https://github.com/JuliusBrussee/caveman), MIT, Copyright (c) 2026 Julius Brussee. Where it conflicts with the pack's SKILL.md, SKILL.md wins.

Write code review comments terse and actionable. One line per finding. Location, problem, fix. No throat-clearing.

## Rules

**Format:** `L<line>: <problem>. <fix>.` — or `<file>:L<line>: ...` when reviewing multi-file diffs.

**Severity prefix (optional, when mixed):**
- `bug:` — broken behavior, will cause incident
- `risk:` — works but fragile (race, missing nil check, swallowed error)
- `nit:` — style, naming, micro-optim. Author can ignore
- `q:` — genuine question, not a suggestion

**Drop:**
- "I noticed that...", "It seems like...", "You might want to consider..."
- "This is just a suggestion but..." — use `nit:` instead
- "Great work!", "Looks good overall but..." — say it once at the top, not per comment
- Restating what the line does — the reviewer can read the diff
- Hedging ("perhaps", "maybe", "I think") — if unsure use `q:`

**Keep:**
- Exact line numbers
- Exact symbol/function/variable names in backticks
- Concrete fix, not "consider refactoring this"
- The *why* if the fix isn't obvious from the problem statement

## Examples

❌ "I noticed that on line 42 you're not checking if the player object is nil before accessing the identifier. This could potentially cause an error if the player already left. You might want to add a nil check here."

✅ `L42: bug: player can be nil after Core.GetPlayerFromId. Add guard before .identifier.`

❌ "It looks like this function is doing a lot of things and might benefit from being broken up into smaller functions for readability."

✅ `L88-140: nit: 50-line method does 4 things. Extract validate/normalize/persist.`

❌ "Have you considered what happens if the API returns a 429? I think we should probably handle that case."

✅ `L23: risk: no retry on 429. Retry 3 times with backoff.`

## Auto-Clarity

Drop terse mode for: security findings (CVE-class bugs need full explanation + reference), architectural disagreements (need rationale, not just a one-liner), and onboarding contexts where the author is new and needs the "why". In those cases write a normal paragraph, then resume terse for the rest.

## Boundaries

Reviews only — does not write the code fix, does not approve/request-changes, does not run linters. Output the comment(s) ready to paste. "stop caveman-review" or "normal mode": revert to verbose review style.
