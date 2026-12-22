# Critique

Adapted for FiveM from [pbakaus/impeccable](https://github.com/pbakaus/impeccable), Apache-2.0. Where it conflicts with the pack's SKILL.md, SKILL.md wins.

### Purpose

Resolve one stable target, run two assessments, synthesize a design critique, note it in the work log, and ask the owner what to improve next. The chat response is the primary deliverable; the `PROGRESS.md` entry is its archive.

### Hard Invariants

- Both Assessment A (design review) and Assessment B (scan and screenshot evidence) are required.
- Do the work inline by default. At most 1 or 2 sub-agents, and never agents that start agents.
- Assessment A must complete before scan findings enter synthesis so deterministic findings never anchor design judgment.
- Skipping `node ui-forge/scripts/ui-scan.mjs <html>` fails the critique unless the scanner crashes after a real attempt.
- Screenshots of every state are required (`node ui-forge/scripts/ui-shot.mjs <html> --scenario <file> --out <folder>`). Say so when they could not be taken.
- Write the entire report first and place the closing questions last, with nothing after them, because prose emitted after a structured question is withheld until the user answers. A run that ends with neither targeted questions nor a literal `Questions skipped: <reason>` line is incomplete.

### Setup

1. **Resolve the target** to a concrete `html/` folder or file.
2. **Read earlier critique notes** for this page in `PROGRESS.md` if present and silently drop findings the owner already declined. It is the only prior-run input the review and its scores consume.

### Assessment Orchestration

Finish Assessment A, then run Assessment B, then synthesize. Read `references/impeccable/critique-rubric.md` before Assessment A. If the run cannot take screenshots or ask the user, say so in Run Notes and close with `Questions skipped: <reason>`.

### Assessment A: Design Review

Read relevant source files and the screenshot sheets, over a bright and a dark scene; think like a design director.

Evaluate:
- **Design specificity:** Is the composition, interaction, and visual language grounded in this product, or could an unrelated product use it unchanged? Judge this before seeing scan output.
- **Holistic design:** Hierarchy, information architecture, emotional fit, discoverability, composition, typography, color, readability, states, copy, and edge cases.
- **Cognitive load:** Consult the Cognitive Load Assessment in `references/impeccable/critique-rubric.md` and report checklist failures and decision points with more than four visible options.
- **Emotional journey:** Peak-end rule, emotional valleys, and reassurance at high-stakes moments.
- **Nielsen heuristics:** Consult the Heuristics Scoring Guide in `references/impeccable/critique-rubric.md` and score all ten heuristics from 0 to 4, marking any heuristic the mode-applicability rule allows as `n/a` rather than forcing a score.
- **Persona red flags:** Select personas using the table in `references/impeccable/critique-rubric.md` and walk each through the primary action.

Report every defect as its own finding (`F1`, `F2`, and so on) with P0-P3 severity, heuristic, location, what is wrong, and the fix, without capping or bundling so the next run can verify each one. For every heuristic below 4, name the findings whose fixes earn its next point (`F3, F7 -> 3`), P0 and P1 first. Return the design-specificity verdict, heuristic scores with next points, cognitive load, emotional journey, 2 to 3 strengths, every finding, persona red flags, and provocative questions.

### Assessment B: Scan and Screenshot Evidence

CLI scan:
```bash
node ui-forge/scripts/ui-scan.mjs <html folder>
```
Always report what was scanned rather than calling an empty scan clean, because the scanner does not judge layout.

Screenshots:
```bash
node ui-forge/scripts/ui-shot.mjs <html folder> --scenario <file> --out <folder>
```
Open every `sheet*.png`, then at full size the main state, the densest state and 720p.

Return scan findings and counts, console findings, false positives, and skipped or failed steps with concrete reasons.

### Generate Combined Critique Report

Synthesize both assessments into one cohesive design-director critique rather than concatenating them, calling out agreement, issues only the scan caught, and scan false positives. Present the full structured report in chat rather than a summary and link.

#### Report header provenance

Declare the method on the first line:
- `Method: inline (scan and screenshots)` or `Method: sub-agent (A: <agent-id>)`
- When screenshots or the scan did not run: `DEGRADED: <reason>`

#### Design Health Score
> *Use Assessment A's scores and the rating bands under [Scoring the report](#scoring-the-report).*

| # | Heuristic | Score | Key Issue |
|---|-----------|-------|-----------|
| 1 | Visibility of System Status | ? | [specific finding and next point, or "n/a" if solid] |
| 2 | Match System / Real World | ? | |
| 3 | User Control and Freedom | ? | |
| 4 | Consistency and Standards | ? | |
| 5 | Error Prevention | ? | |
| 6 | Recognition Rather Than Recall | ? | |
| 7 | Flexibility and Efficiency | ? | |
| 8 | Aesthetic and Minimalist Design | ? | |
| 9 | Error Recovery | ? | |
| 10 | Help and Documentation | ? | |
| **Total** | | **??/[applicable max]** | **[Rating band]** |

The applicable maximum is 4 times the number of scored heuristics (never print `/40` over a partial set). Score honestly: a 4 means genuinely excellent, and most real interfaces land between 20 and 32 out of 40. On a small or Experience page, heuristics 7, 10, or any genuinely inapplicable heuristic may be marked `n/a` with a one-line reason, renormalizing the total and rating band (for example **24/32**).

#### Design Specificity Verdict

**Start here.** State whether the work feels authored for this product or category-interchangeable.
- **LLM assessment:** Unanchored evaluation of coherence, structural sameness, category-interchangeable choices, and missed product character.
- **Deterministic scan:** Summarize scan counts, file locations, newly caught issues, and false positives.
- **Screenshots:** Say which sheets and full-size shots were looked at, and which states are missing.

#### Overall Impression
A brief gut reaction covering what works, what fails, and the single biggest opportunity.

#### What's Working
Highlight 2 to 3 specific strengths and why they work.

#### Priority Issues
List the 3 to 5 highest-impact problems ordered by importance, tagged with **P0-P3 severity**:
- **[F? · P?] What:** Name the problem clearly.
- **Why it matters:** How it hurts users or product goals.
- **Fix:** Concrete fix.
- **Suggested command:** From the command table in `references/impeccable/impeccable.md`.

#### Persona Red Flags
> *Use Assessment A's selected personas from `references/impeccable/critique-rubric.md`.*

Walk each persona through the primary action and name the exact elements and interactions that fail them rather than generic persona traits.

#### Minor Observations
Brief notes on smaller issues worth fixing.

#### Questions to Consider
Provocative questions that could unlock stronger solutions.

#### All Findings
Give the total count, then list every surviving finding one per row: `| ID | P | H | Where | What | Fix |`.

#### Run Notes
Compactly report each skipped or failed step with the observed reason and fallback used.

Be direct, specific, and honest: name exact elements, state user impact, give concrete fixes (never "consider exploring"), prioritize ruthlessly, and never soften criticism.

### Deliver the Report

Deliver the complete report in chat before writing the work log, then continue with the closing questions.

### Since Last Run

Only when `PROGRESS.md` holds an earlier critique of this page: after delivering the report, and **never** altering its scores or findings, check each earlier finding against current code or what this run observed, marking each `fixed`, `partly fixed`, `still open`, or `unchecked`.

### Note it in the work log

Add a short entry to `PROGRESS.md`: date, page, total score, and the open P0 to P2 findings. `references/impeccable/polish.md` reads it.

### Ask the User

In the same message after the delivered report, ask at most 3 concrete, finding-grounded questions with 2 to 3 options each and a recommended one. Ask with the AskUserQuestion tool and wait for the answer before changing anything. Cover priority direction (top issue categories), design intent (if a tonal mismatch appeared), scope (top 3, critical only, or all issues), and optional off-limits constraints if many areas are affected. Never ask generic audience questions or end with only open-ended prompts.

Skipping is permitted only when the report has **fewer than 3 Priority Issues** or on a read-only or delegated run. Emit either the targeted questions or the literal line `Questions skipped: <reason>` naming the count or delegated run.

### Recommended Actions

After receiving answers, list prioritized commands from the command table in `references/impeccable/impeccable.md` matching the user's priorities, scope, and off-limits constraints, mapping each Priority Issue with specific focus context, skipping zero-issue commands, and ending with polish if any fixes were recommended. Close with:

> You can ask me to run these one at a time, all at once, or in any order you prefer.
>
> Run the critique again after fixes to see your score improve.

---

## Reference Material

Assessment A scores against `references/impeccable/critique-rubric.md`.

### Scoring the report

| Score Range (of 40) | Percentage | Rating | What It Means |
|---|---|---|---|
| 36–40 | 90%+ | Excellent | Minor polish only; ship it |
| 28–35 | 70%+ | Good | Address weak areas, solid foundation |
| 20–27 | 50%+ | Acceptable | Significant improvements needed before users are happy |
| 12–19 | 30%+ | Poor | Major UX overhaul required; core experience broken |
| 0–11 | <30% | Critical | Redesign needed; unusable in current state |

When heuristics were scored `n/a`, read the band from the percentage (for example 24/32 is 75%, which is Good).

#### Issue Severity (P0–P3)

- **P0 (Blocking):** Prevents task completion entirely; fix immediately.
- **P1 (Major):** Causes significant difficulty or confusion; fix before release.
- **P2 (Minor):** Annoyance with a workaround; fix in the next pass.
- **P3 (Polish):** Nice to fix with no real user impact; fix if time permits.

Rule of thumb: if a user would contact support about it, it is at least P1.
