# Executing Plans

Adapted for FiveM from [obra/superpowers](https://github.com/obra/superpowers), MIT, Copyright (c) 2025 Jesse Vincent. Where it conflicts with the pack's SKILL.md, SKILL.md wins.

Execute the plan yourself, task by task, in this session: no implementer
subagent per task, no reviewer per task. One review of the whole change
at the end.

**Why inline:** An implementer and a reviewer per task each re-read the
codebase from zero. Inline execution pays for one context (yours). What
it gives up is a fresh context per task and a second pair of eyes per
task. This skill keeps what those two things bought, by other means: the
task text is the spec, the ledger is your memory, the checks that can
fail are the per-task gate, and the final review is the second look.

**Core principle:** The plan already did the thinking. Execute it exactly,
prove each step with a check that could have failed, and leave a
record that survives your own forgetting.

**Back up first:** before your first edit, copy each resource the plan
touches to `_backup/<YYYY-MM-DD>/<resource>`. The house has no git for
resources; the backup is the base every diff is cut from.

**Narration:** between tool calls, narrate at most one short line — the
ledger and the tool results carry the record.

**Continuous execution:** Do not pause to check in with your human partner
between tasks. They chose inline execution to spend less, not to answer
"should I continue?" after every task. Execute all tasks from the plan
without stopping.

**Rulings, not stalls.** Conflicts, ambiguities, plan defects — decide them.
The spec is the binding authority, the plan is its argument, and your
judgment settles what neither answers. Record every decision in the ledger
as `Ruling: <what you decided> — <why> — <what it costs if wrong>`, and keep
going. Deviating from the plan without a ledgered ruling is a decision made
in secret.

Four things stop you, and only these: an irreversible or destructive
operation; a security-sensitive action; a side effect outside this machine
that norms say you ask about first (restarting the live server with
players on it, pushing to a public place); and a plan so broken that every path forward is a guess. For
those, stop and ask.

## When to Use

- You have a plan from `references/superpowers/writing-plans.md` and you are executing
  it yourself, which is the default.

## The Process

```dot
digraph process {
    rankdir=TB;

    subgraph cluster_per_task {
        label="Per Task";
        "Take the task: read its text" [shape=box];
        "Work the steps in order: run every check, read every output" [shape=box];
        "Step output matches plan's Expected?" [shape=diamond];
        "Plan wrong? Rule and ledger. Code wrong? systematic-debugging" [shape=box];
        "Completion contract met?" [shape=diamond];
        "Ledger the result; mark todo complete" [shape=box];
    }

    "Setup: backup + ledger, read plan + spec, pre-flight scan" [shape=box];
    "More tasks remain?" [shape=diamond];
    "Final whole-change review against the backup" [shape=box];
    "Re-grade, then: Critical/Important → ONE fix pass, each fix checked; Minor → ledger" [shape=box];
    "Report per references/verify.md" [shape=box style=filled fillcolor=lightgreen];

    "Setup: backup + ledger, read plan + spec, pre-flight scan" -> "Take the task: read its text";
    "Take the task: read its text" -> "Work the steps in order: run every check, read every output";
    "Work the steps in order: run every check, read every output" -> "Step output matches plan's Expected?";
    "Step output matches plan's Expected?" -> "Plan wrong? Rule and ledger. Code wrong? systematic-debugging" [label="no"];
    "Plan wrong? Rule and ledger. Code wrong? systematic-debugging" -> "Work the steps in order: run every check, read every output";
    "Step output matches plan's Expected?" -> "Completion contract met?" [label="yes, last step"];
    "Completion contract met?" -> "Work the steps in order: run every check, read every output" [label="no - finish the task"];
    "Completion contract met?" -> "Ledger the result; mark todo complete" [label="yes"];
    "Ledger the result; mark todo complete" -> "More tasks remain?";
    "More tasks remain?" -> "Take the task: read its text" [label="yes"];
    "More tasks remain?" -> "Final whole-change review against the backup" [label="no"];
    "Final whole-change review against the backup" -> "Re-grade, then: Critical/Important → ONE fix pass, each fix checked; Minor → ledger";
    "Re-grade, then: Critical/Important → ONE fix pass, each fix checked; Minor → ledger" -> "Report per references/verify.md";
}
```

## Setup

**Back up before your first edit** (`_backup/<YYYY-MM-DD>/<resource>`, one
resource at a time). This is not a stop: it needs no permission, so do it
and keep going. Name the backup in your final message.

Conversation memory does not survive compaction. An inline executor that
loses its place re-implements tasks that are already done, paid for in your
own context.
Track progress in a ledger file, not only in todos. Harness todos are a
live view; the ledger is the record.

- The ledger is the plan's section in `PROGRESS.md`. Its first line names
  the plan: `# Ledger — plan: <plan file path>`.
- Check it before you start. If its first line names your plan file, tasks
  with a `Task <N>: complete` line are DONE — do not redo them; resume at
  the first task without one. After compaction, trust the ledger and the
  diff against `_backup` over your own recollection. A ledger that names a
  different plan file is another plan's progress: leave it and start your
  own, fresh.

Read the plan once, note its context and Global Constraints, and create a
todo per task. If the plan names a Spec, read that too: the spec is the
authority the plan argues from, and conflicts inside the plan resolve
against it. A plan with no reachable spec gets a ledger note saying so —
rulings made without one are provisional.

Before Task 1, scan the plan for conflicts between tasks. The plan's
Interfaces blocks tell you where to look: for every task that consumes
what an earlier task produces, one ledger row — the two tasks, what one
produces against what the other consumes, and what you found. Tasks that
share nothing get no row; a plan whose tasks share nothing gets the single
line `Pre-flight: no shared interfaces`. Rule on each conflict a row
surfaces with the spec as the binding authority, record the ruling beside
its row, and start Task 1. Each task's own text is checked when you read
its brief, not here.

## The Task Loop

Everything you print, and every tool result, stays resident in your
context for the rest of the session. Read long output by its tail and
exit code; read the task, not the whole plan.

### 1. Take the task

- Read the task's text for every task, including ones you remember from
  setup: what you remember is a summary, the plan has the exact values,
  signatures, and checks.
- Mark the task's todo in_progress.

Every tool call is a turn that re-reads your whole context. Bookkeeping
rides along with work — a ledger line in the same call as the check,
never in a call of its own.

### 2. Work the steps

Follow the plan's steps in order. What can be checked outside the game is
`node scripts/lint-resource.mjs <resource>`, the contract diff in
`references/verify.md`, and `node ui-forge/scripts/ui-shot.mjs` for NUI;
the owner tests in game. A check that could not have failed is a finding
about the check.

Every step that runs a command has an `Expected:` line. Run the command,
read its output, and compare. Three outcomes:

- **Matches.** Next step.
- **The code is wrong.** Use `references/superpowers/systematic-debugging.md`. Find the
  cause; never patch the symptom to make the step's output match.
- **The plan is wrong** — a step contradicts the spec, an interface from an
  earlier task doesn't match what this task consumes, a command that
  cannot work. Rule on the smallest change that satisfies the spec, ledger
  it as `Task <N>: Ruling: <finding> — <what you decided and why>`, and
  continue. The ruling is carried, not remembered: later tasks that touch
  the same interface read it from the ledger.

### 3. The completion contract

Before a task's ledger line, all of the following are true, with evidence
in this session — not inferred from the diff looking right:

- Every check the task names ran in this task, and you read
  the output.
- The final check run for the task passed, after its last edit.
- Every `Expected:` line in the task was compared against real output.
- Every deviation from the task has a `Ruling:` line in the ledger.

**REQUIRED:** `references/superpowers/verification-before-completion.md` governs
the claim. If any item is missing, the task is not complete: finish it.

### 4. Complete the task

Append the completion line to the ledger:

`Task <N>: complete (checks: <command> → exit 0 — <last line>)`

A failing run records nothing; the task is not complete. When it records,
mark the todo complete and take the next task.

## Final Review

Before the review, finish the plan's closing sections. Read them and run
every check they name, comparing each `Expected:` line; fix any failure
like a failing step. Plan-authoring notes (self-review, execution handoff)
are not steps.

Then read `references/superpowers/code-reviewer.md` and perform that review yourself
against the diff between `_backup` and the resource, as a separate pass
after the last task's ledger line, with the plan's Review Focus section if
it has one (the input classes and failure modes the plan's checks do not
exercise — check each deliberately). Only when the owner asks for a fresh
reviewer, dispatch one subagent with that file; it starts no agents. Write
`Final review: self-review` to the ledger and say so in your final
message: a self-review by the author is weaker than a fresh reviewer, and
your human partner decides whether that is enough.

Sort the findings before you act on any of them. The reviewer's severity
labels are advice; the gate is yours. Its "Declined to judge" list is
yours too: every line there is a ruling you make and ledger, exactly like
a plan conflict — `Final: Ruling: <behavior the reviewer set aside> —
<what a reasonable person using this software gets, and why that stands
or why it is now a finding> — <cost if wrong>`. Re-grade first, by effect: the
spec is a vision document, and a finding's grade is what a reasonable
person using this software gets if it ships, not whether the spec names
the input that triggers it — a reviewer who set a finding at Minor
because the spec was silent has graded the spec, not the effect. Then:

- **Critical and Important** enter the fix pass.
- **Minor** goes to the ledger as `Final: minor (deferred): <one-liner>`
  and to your final message under "Deferred minors". Minors never enter
  the fix pass, and never become rulings — a ruling is a decision about a
  conflict, not a note that you declined a polish suggestion.

Fix the Critical and Important findings in ONE pass. For each fix: a check
or a reproduction that fails before it and passes after it where one can
exist outside the game, then lint and the contract diff again. Record each
in the ledger as `Final: fixed <finding> — <check> fail→pass, lint
<result>`. A finding only the game can show goes into ต้องลองในเกม.

A finding you decide not to fix is a ruling — `Final: Ruling: <finding> —
<why the code stands> — <cost if wrong>` — and reaches your human partner
in the rulings list. There is no second fix pass.

## Finish

Before you delete anything, collect every ledger line containing
`Ruling:` into your final message under "Rulings I made", in the order you
made them, each with what it costs if wrong, and every `minor (deferred)`
line under "Deferred minors". Both lists are exhaustive. Your final
message is the only place the decisions you took on your human partner's
behalf — and the findings you chose not to act on — reach them.

When the final review is clean, keep `_backup`; it is the only way back.
Report with the template in `references/verify.md`.

## Common Rationalizations

| Excuse | Reality |
|--------|---------|
| "They said implement it, so a backup is extra" | The request is to do the work, not to lose the old version. Back up first. |
| "I remember what Task N says" | You remember a summary. The plan has the exact values. Read it. |
| "The plan's code is right, skip the check" | A check you never ran proves nothing. It is one step. Run it. |
| "I'll run all checks at the end instead of per step" | Per-step runs are how you learn which step broke it. The end-of-task run is the contract, not a substitute. |
| "The plan is wrong here, I'll just do the right thing" | Do the right thing and ledger the ruling. Unledgered deviation is a decision made in secret. |
| "I'll write the ledger lines after a few tasks" | Compaction does not wait for a convenient moment. One line per task, in the same message as the check. |
| "Let me check in before the next task" | They chose inline to spend less. Progress prompts spend their time instead. Only the four stops stop you. |
| "I read each edit as I made it; the final review is redundant" | Edits read one by one hide what they do together. Read the whole diff against the backup. |
| "Checks should pass, the change was trivial" | "Should" is not evidence. The contract requires the command and its output. |
| "The review costs time, I'll skip it" | Inline already removed the per-task reviewers. One review of the whole change is the floor, not the ceiling. |
| "The reviewer said Minor, so it's Minor" | The label graded the spec's silence. Grade what the person gets. Re-grade, then gate. |
| "The fix is obvious, no need to reproduce it" | Reproducing it is the only proof the finding was real and is now gone. Without it you have a diff and a hope. |
| "I'll fix the minors too while I'm in there" | Every minor you fix is an edit and a check run your partner did not ask for. Ledger them; your partner decides. |
