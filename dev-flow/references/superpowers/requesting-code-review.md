# Requesting Code Review

Adapted for FiveM from [obra/superpowers](https://github.com/obra/superpowers), MIT, Copyright (c) 2025 Jesse Vincent. Where it conflicts with the pack's SKILL.md, SKILL.md wins.

Review the change with `references/superpowers/code-reviewer.md` to catch issues before they cascade. By default you run it yourself as a separate pass. When the owner asks for a fresh reviewer, dispatch one code reviewer subagent that starts no agents; it gets precisely crafted context for evaluation — never your session's history.

**Core principle:** Review early, review often.

## When to Request Review

**Mandatory:**
- After completing major feature
- Before handing the resource to the owner

**Optional but valuable:**
- When stuck (fresh perspective)
- Before refactoring (baseline check)
- After fixing complex bug

**Executing a plan?** `references/superpowers/executing-plans.md` ends with one whole-change review. Follow its review steps; don't add a review after each task.

## How to Request

**1. Get the two folders:**
```bash
git -c core.autocrlf=false diff --no-index --stat "_backup/<YYYY-MM-DD>/<resource>" "<resource>"
```

**2. Review, or dispatch the reviewer:**

Fill the template at `references/superpowers/code-reviewer.md`

**Placeholders:**
- `[DESCRIPTION]` - Brief summary of what you built
- `[PLAN_OR_REQUIREMENTS]` - What it should do
- `[BACKUP_PATH]` - The backup folder
- `[RESOURCE_PATH]` - The edited resource

**3. Act on feedback:**
- Fix Critical issues immediately
- Fix Important issues before proceeding
- Note Minor issues for later
- Push back if reviewer is wrong (with reasoning)

## Common Rationalizations

| Excuse | Reality |
|--------|---------|
| "I wrote it, I don't need to read it again" | Read the whole diff with the template as if someone else wrote it. |
| "The reviewer needs my whole session history to understand the change" | Hand it precisely crafted context, never your session's history. That keeps the reviewer on the work product, not your thought process. |

## Red Flags

**Never:**
- Skip review because "it's simple"
- Ignore Critical issues
- Proceed with unfixed Important issues
- Argue with valid technical feedback

**If reviewer wrong:**
- Push back with technical reasoning
- Show code/checks that prove it works
- Request clarification

See template at: `references/superpowers/code-reviewer.md`
