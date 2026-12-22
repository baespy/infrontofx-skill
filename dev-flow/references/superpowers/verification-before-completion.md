# Verification Before Completion

Adapted for FiveM from [obra/superpowers](https://github.com/obra/superpowers), MIT, Copyright (c) 2025 Jesse Vincent. Where it conflicts with the pack's SKILL.md, SKILL.md wins.

## Overview

**Core principle:** Evidence before claims, always. The commands and report template for resources are in `references/verify.md`.

**Violating the letter of this rule is violating the spirit of this rule.**

## The Iron Law

```
NO COMPLETION CLAIMS WITHOUT FRESH VERIFICATION EVIDENCE
```

If you haven't run the verification command in this message, you cannot claim it passes.

## The Gate Function

```
BEFORE claiming any status or expressing satisfaction:

1. IDENTIFY: What command proves this claim?
2. RUN: Execute the FULL command (fresh, complete)
3. READ: Full output, check exit code, count failures
4. VERIFY: Does output confirm the claim?
   - If NO: State actual status with evidence
   - If YES: State claim WITH evidence
5. ONLY THEN: Make the claim

Skip any step = lying, not verifying
```

## Common Failures

| Claim | Requires | Not Sufficient |
|-------|----------|----------------|
| Lint clean | `lint-resource` output: 0 errors, exit 0 | Previous run, "should pass" |
| Contracts intact | Contract diff vs `_backup`: no missing lines | Partial check, extrapolation |
| UI works | `ui-shot` error=0, sheets looked at | Scan passing, code looks good |
| Bug fixed | Original symptom reproduced, then gone | Code changed, assumed fixed |
| Works in game | The owner reports it | Lint passing |
| Agent completed | Diff vs `_backup` shows changes | Agent reports "success" |
| Requirements met | Line-by-line checklist | Lint passing |

## Red Flags - STOP

- Using "should", "probably", "seems to"
- Expressing satisfaction before verification ("Great!", "Perfect!", "Done!", etc.)
- About to report or hand off without verification
- Trusting agent success reports
- Relying on partial verification
- Thinking "just this once"
- Tired and wanting work over
- **ANY wording implying success without having run verification**

## Rationalization Prevention

| Excuse | Reality |
|--------|---------|
| "Should work now" | RUN the verification |
| "I'm confident" | Confidence ≠ evidence |
| "Just this once" | No exceptions |
| "Linter passed" | Linter ≠ game |
| "Agent said success" | Verify independently |
| "I'm tired" | Exhaustion ≠ excuse |
| "Partial check is enough" | Partial proves nothing |
| "Different words so rule doesn't apply" | Spirit over letter |

## Key Patterns

**Lint:**
```
✅ [Run lint] [See: 0 error(s), exit 0] "Lint passes"
❌ "Should pass now" / "Looks correct"
```

**Reproduction (red-green):**
```
✅ Reproduce (fails) → Fix → Run (pass) → Old version from _backup still fails
❌ "I've fixed it" (without ever seeing it fail)
```

**In game:**
```
✅ [Lint, contract diff, ui-shot] "ตรวจแล้ว ... ต้องลองในเกม ..."
❌ "Lint passed, so it works in game"
```

**Requirements:**
```
✅ Re-read plan → Create checklist → Verify each → Report gaps or completion
❌ "Lint passes, phase complete"
```

**Agent delegation:**
```
✅ Agent reports success → Diff vs _backup → Verify changes → Report actual state
❌ Trust agent report
```

## When To Apply

**ALWAYS before:**
- ANY variation of success/completion claims
- ANY expression of satisfaction
- ANY positive statement about work state
- Handoff, task completion
- Moving to next task
- Delegating to agents

**Rule applies to:**
- Exact phrases
- Paraphrases and synonyms
- Implications of success
- ANY communication suggesting completion/correctness
