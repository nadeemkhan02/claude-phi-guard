---
description: Write, PHI-review and fix loop (max 3 rounds) for a healthcare feature
argument-hint: <what to build or change>
---
Run this loop for the task: $ARGUMENTS

1. Use the `phi-guard:writer` subagent to do the task, with synthetic data only.
2. Use the `phi-guard:reviewer` subagent to review every file that was created or changed. It is read-only.
3. If the reviewer returns `VERDICT: PASS`, stop and report the files changed.
4. If it returns `VERDICT: FAIL`, give the findings to the `phi-guard:writer` subagent to fix, then go back to step 2.
5. Stop after 3 review rounds. If it still fails, do not keep trying. Report the open findings and ask the human what to do.

Never show or repeat a suspected PHI value in your reports. Describe it instead. The PHI hook runs automatically on every write; if it blocks a write, the writer must switch to synthetic values and must not work around it.
