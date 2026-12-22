# Polish

Adapted for FiveM from [pbakaus/impeccable](https://github.com/pbakaus/impeccable), Apache-2.0. Where it conflicts with the pack's SKILL.md, SKILL.md wins.

> **Additional context needed**: quality bar and shipping constraints.

Polish is refinement, never concealed redesign. Preserve the incumbent visual world, content, behavior, and everything outside scope. If the concept itself is wrong, say so and recommend redesign or `references/impeccable/bolder.md` instead of smuggling in a replacement.

A scan result is defect evidence, not proof of quality. Inspect the rendered experience and real interaction path.

## 1. Establish the system

Read the direction lines, representative tokens, shared components, patterns, and neighboring flows, or follow coherent project conventions when no formal system exists. Classify each drift before fixing it: a **missing token** that needs a reusable value, a **one-off implementation** that a shared component should replace, a **conceptual mismatch** against comparable product areas, or a **local defect** that is incomplete or inconsistent. Fix the cause at the narrowest correct level, and ask whenever a binding system principle cannot be inferred.

## 2. Gather the evidence

Capture every state with `node ui-forge/scripts/ui-shot.mjs <html> --scenario <file> --out <folder>` and run `node ui-forge/scripts/ui-scan.mjs <html>`. Check functional completeness, quality bar, time and scope constraints, and real states, content lengths, and input methods.

If `PROGRESS.md` holds an earlier critique of this page, read it as one input and fold its open P0 and P1 findings into your pass. Run an independent pass either way.

## 3. Triage

Fix functional defects before cosmetic ones, in order: (1) broken or blocked tasks, lost input, misleading state, and unreadable text; (2) missing loading, empty, error, success, disabled, busy, and not-allowed states; (3) flow, hierarchy, scaling, and design-system drift; (4) visual and motion inconsistencies; (5) code and asset cleanup. Do not perfect one corner while leaving the rest below the same quality bar.

## 4. Polish the whole path

- **Flow and hierarchy:** Match neighboring mental models, terminology, disclosure, and close patterns. Make the primary task and state obvious without flattening everything to equal weight, and connect arrival, transition, empty, and recovery states seamlessly.
- **Layout and type:** Align to the grid and spacing scale optically as well as mathematically, with tight groups and generous separation. Keep same-role typography consistent and test measure, wrapping, long Thai text, font loading, and every shot size.
- **Color, imagery, and icons:** Use semantic tokens across themes, verify text, control, and focus contrast in every state, keep icon families and optical alignment coherent, and prevent image layout shift with proper aspect ratios and alt text.
- **Interaction and state:** Complete default, hover, focus, active, disabled, loading, error, and success states with visible keyboard focus, logical tab order, labels, and click targets that are easy to hit. Keep motion coherent, interruptible, and purposeful without adding animation just to make polish visible, and test long, missing, Thai, no-reply, slow, and not-allowed content.
- **Content and code:** Keep terminology, capitalization, punctuation, and factual copy consistent, and ask before changing claims. Remove debug code, dead styles, and polish-created duplication, replace one-offs with shared components, and promote only genuinely reusable values to tokens.

## 5. Verify and finish

Walk the complete path again with mouse and keyboard across the shot sizes. Confirm every state, contrast, focus, console health, layout shift, image loading, the NUI contract, and agreement with the direction lines and scope.

Run `node ui-forge/scripts/ui-scan.mjs <html>` and `node ui-forge/scripts/ui-shot.mjs <html> --scenario <file> --out <folder>` again. Fix real defects, document only narrow intentional exceptions, and finish with no accidental churn or temporary artifacts; the backup stays in `_backup/<YYYY-MM-DD>/<resource>` and the work is noted in `PROGRESS.md`.

When this pass clears a finding taken from `PROGRESS.md`, mark it fixed there. Never mark one that was not checked.
