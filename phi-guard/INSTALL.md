# Install in your project

This is a demo control for keeping PHI out of AI-written code. It is not a HIPAA compliance guarantee, and your security and compliance team should review it before you rely on it.

## 1. Copy these into your project root
```
.claude/agents/writer.md
.claude/agents/reviewer.md
.claude/commands/review-phi.md
PLACEHOLDERS.md           (share with your team)
.claude/settings.json      (merge the "hooks" block if you already have one)
hooks/phi_check.py
hooks/phi_config.json
```
Needs `python3` on the machine. Commit them to git so the whole team gets the same protection.

## 2. Tune it to your data (important)
Edit `hooks/phi_config.json`:
- `mrn_pattern`: the regex for your MRN format.
- `allow_values`: known-fake values the hook should let through.
- `exempt_paths`: leave empty unless you must (anything under an exempt path skips the check).

Then run `python3 -I hooks/test_phi_check.py` and try the hook on fake samples shaped like your own data.

## 3. Use it
- Ask Claude for a feature and name the agent: "use the writer agent to ...".
- Or run the whole loop with one command: `/review-phi build a FHIR Patient lookup`.
- The hook runs on every Write, Edit, MultiEdit, NotebookEdit and Bash call without any action from you.
- It also scans each prompt you send. A prompt with PHI or a secret (API key, token, password) is blocked before Claude sees it, and the message tells you which placeholder to use. See `PLACEHOLDERS.md`.
- Blocks are recorded in `.claude/phi-audit.log` (rule and line only, never the value). Add it to `.gitignore`.

## Optional: check commits too
For text typed outside Claude, add the same scanner as a git pre-commit hook:
```
printf '#!/bin/sh\npython3 hooks/scan_staged.py\n' > .git/hooks/pre-commit && chmod +x .git/hooks/pre-commit
```
It checks only the lines you are adding, ignores weak signals in test files, and never prints values.

## Known gaps
- Prompt scanning covers pasted text only, not screenshots or attachments. Rotate any real secret that was pasted anywhere.
- Regex only: misses names in plain prose and values assembled at runtime. The reviewer agent helps but also misses things.
- Checks only what Claude writes through its tools. Text typed by humans, or written by other tools, is not checked. Add the same script to a git pre-commit hook or CI for that.
- Date, phone and address patterns can flag harmless values. Use `allow_values` to quiet known-safe ones.
- Fails closed on unreadable input, so a broken config blocks all writes until fixed.
- Tested on a small synthetic set; the rules were tuned on it, so real-world rates will be lower.
