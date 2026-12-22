# Audit

Adapted for FiveM from [pbakaus/impeccable](https://github.com/pbakaus/impeccable), Apache-2.0. Where it conflicts with the pack's SKILL.md, SKILL.md wins.

Run systematic **technical** quality checks and generate a comprehensive report. Don't fix issues; document them for other commands to address.

This is a code-level audit, not a design critique. Check what's measurable and verifiable in the implementation.

## Diagnostic Scan

Run comprehensive checks across 5 dimensions and score each from 0 to 4 using the criteria below. Run `node ui-forge/scripts/ui-scan.mjs <html>` and `node ui-forge/scripts/ui-shot.mjs <html> --scenario <file> --out <folder>` first.

### 1. Readability and Input

**Check for**:
- **Contrast issues**: Text contrast ratios < 4.5:1, or < 3:1 for large text, over bright and dark scenes
- **Color only**: State or meaning carried by colour alone
- **Keyboard**: Where the page uses it, missing focus indicators, illogical tab order, keyboard traps, ESC not closing
- **Controls**: Divs instead of `<button>`, inputs without labels, poor error messaging
- **Images**: Missing `alt` or broken item images

**Score 0-4**: 0=Unreadable in game, 1=Major gaps, 2=Partial (some effort, significant gaps), 3=Good (4.5:1 mostly met, minor gaps), 4=Excellent (readable and operable in every state)

### 2. Performance

**Check for**:
- **Layout thrashing**: Reading/writing layout properties in loops
- **Expensive animations**: Casual layout-property animation, unbounded blur/filter/shadow effects, or effects that visibly drop frames
- **Missing optimization**: Oversized images, unoptimized assets
- **will-change overuse**: `will-change` applied broadly or left on at rest (it is a targeted hint for known expensive animations, not a baseline requirement)
- **Weight**: Unnecessary imports, unused dependencies, remote files
- **Render performance**: Unnecessary re-renders, list rebuilt on click, loops or timers running while the page is hidden

**Score 0-4**: 0=Severe issues (layout thrash, unoptimized everything), 1=Major problems (rebuilds, expensive animations), 2=Partial (some optimization, gaps remain), 3=Good (mostly optimized, minor improvements possible), 4=Excellent (fast, lean, well-optimized)

### 3. Theming

**Check for**:
- **Hard-coded colors**: Colors not using design tokens
- **Inconsistent tokens**: Using wrong tokens, mixing token types

**Score 0-4**: 0=No theming (hard-coded everything), 1=Minimal tokens (mostly hard-coded), 2=Partial (tokens exist but inconsistently used), 3=Good (tokens used, minor hard-coded values), 4=Excellent (full token system, one block changes the look)

### 4. Scaling

**Check for**:
- **Raw units**: Sizes in `px`, `rem` or viewport units instead of `calc(N * var(--px))`
- **Overflow**: Clipped or overlapping content at 720p, ultrawide, 4:3
- **Long text**: Layouts that break with the longest Thai name or a large number
- **Click targets**: Controls too small or too close to hit reliably with a mouse

**Score 0-4**: 0=Works at one resolution only, 1=Major breakage, 2=Partial (rough edges), 3=Good (minor overflow), 4=Excellent (same at every shot size)

### 5. Implementation Integrity (CRITICAL)

Run `node ui-forge/scripts/ui-scan.mjs <html>` and verify each finding in context. Look for repeated implementation shortcuts, design-system drift, misleading or decorative content, and structure that is interchangeable with an unrelated product. Keep deterministic findings separate from visual judgment and call out false positives.

**Score 0-4**: 0=systemic drift, 1=major repeated failures, 2=several verified issues, 3=minor isolated issues, 4=coherent and intentional

## Generate Report

### Audit Health Score

| # | Dimension | Score | Key Finding |
|---|-----------|-------|-------------|
| 1 | Readability and Input | ? | [most critical issue or "--"] |
| 2 | Performance | ? | |
| 3 | Theming | ? | |
| 4 | Scaling | ? | |
| 5 | Implementation Integrity | ? | |
| **Total** | | **??/20** | **[Rating band]** |

**Rating bands**: 18-20 Excellent (minor polish), 14-17 Good (address weak dimensions), 10-13 Acceptable (significant work needed), 6-9 Poor (major overhaul), 0-5 Critical (fundamental issues)

### Implementation Integrity Verdict
**Start here.** Pass/fail: does the implementation express a coherent product-specific system? Cite verified evidence and scan findings.

### Executive Summary
- Audit Health Score: **??/20** ([rating band])
- Total issues found (count by severity: P0/P1/P2/P3)
- Top 3-5 critical issues
- Recommended next steps

### Detailed Findings by Severity

Tag every issue with **P0-P3 severity**:
- **P0 Blocking**: Prevents task completion. Fix immediately
- **P1 Major**: Significant difficulty or unreadable text. Fix before release
- **P2 Minor**: Annoyance, workaround exists. Fix in next pass
- **P3 Polish**: Nice-to-fix, no real user impact. Fix if time permits

For each issue, document:
- **[P?] Issue name**
- **Location**: Component, file, line
- **Category**: Readability / Performance / Theming / Scaling / Implementation Integrity
- **Impact**: How it affects users
- **Standard**: Which rule it breaks (contrast ratio, `skills/ui/foundation.md`), if applicable
- **Recommendation**: How to fix it
- **Suggested command**: Which command to use, from the table in `references/impeccable/impeccable.md`

### Patterns & Systemic Issues

Identify recurring problems that indicate systemic gaps rather than one-off mistakes:
- "Hard-coded colors appear in 15+ components, should use design tokens"
- "Text under 11 at 1080p throughout the list"

### Positive Findings

Note what's working well: good practices to maintain and replicate.

## Recommended Actions

List recommended commands in priority order (P0 first, then P1, then P2):

1. **[P?] command-name**: Brief description (specific context from audit findings)
2. **[P?] command-name**: Brief description (specific context)

**Rules**: Only recommend commands from the table in `references/impeccable/impeccable.md`. Map findings to the most appropriate command. End with polish as the final step if any fixes were recommended.

After presenting the summary, tell the user:

> You can ask me to run these one at a time, all at once, or in any order you prefer.
>
> Run the audit again after fixes to see your score improve.

Keep P3s few: a long tail of minor issues buries the ones that matter.

**Avoid**:
- Report issues without explaining impact (why does this matter?)
- Provide generic recommendations (be specific and actionable)
- Skip positive findings (celebrate what works)
- Forget to prioritize (everything can't be P0)
- Report false positives without verification

## Save the Report

After delivering the report in chat, add a short entry to `PROGRESS.md`: date, page, total score, and the open P0 to P2 findings. Saving never replaces delivering the report in chat first.
