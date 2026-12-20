# claude-phi-guard

Keep PHI and secrets out of AI-written healthcare code. A [Claude Code](https://code.claude.com) setup with three layers:

- **Hook** (no AI, always on): scans every prompt you send and every file save or command Claude runs. If it sees PHI or a secret, the action is blocked and you are told which placeholder to use.
- **Writer agent**: builds features with synthetic data or placeholders only, and refuses unsafe requests.
- **Reviewer agent** (read-only): checks code, fixtures, logs, errors, comments and PR text. Returns `PASS` or `FAIL` with `file:line` findings.
- **`/review-phi <task>`**: write, review, fix loop (max 3 rounds, then it asks you).

> **Demo only. Synthetic data only. This is not a HIPAA compliance guarantee.** Read [Known gaps](#known-gaps) before relying on it.

## Quick start (copy two folders)

1. Click **Code, Download ZIP** (or clone this repo).
2. Copy `phi-guard/.claude/`, `phi-guard/hooks/` and `phi-guard/PLACEHOLDERS.md` into your project root. If you already have `.claude/settings.json`, merge the `hooks` block instead of overwriting.
3. Add `.claude/phi-audit.log` to your `.gitignore`.
4. Edit `hooks/phi_config.json` for your data (see [Tuning](#tuning)).
5. Restart Claude Code in your project and accept the hooks trust prompt.
6. Try it: send a prompt containing a made-up SSN-shaped number. It should be blocked before Claude sees it.

Use it: `/review-phi build a FHIR Patient lookup using synthetic data`

### One command instead
```
git clone https://github.com/nadeemkhan02/claude-phi-guard.git
cd claude-phi-guard && ./install.sh /path/to/your/project --dry-run   # preview
./install.sh /path/to/your/project                                    # copy, never overwrites
```
`install.sh` is short; read it before you run it.

### Or as a plugin (experimental)
```
/plugin marketplace add nadeemkhan02/claude-phi-guard
/plugin install phi-guard@claude-phi-guard
```
Then use `/phi-guard:review-phi <task>`. Plugin names carry the `phi-guard:` prefix. Copying the folders is the better-tested route.

## What it blocks

| Kind | Examples |
|---|---|
| PHI | SSN, MRN, birth date, phone, email, street address, ZIP, insurance or member ID, log lines that print patient fields |
| Secrets | AWS keys, `sk-` API keys, GitHub and Slack tokens, Google API keys, JWTs, private keys, `Bearer` tokens, `password = '...'` values, passwords in connection strings |

It checks Write, Edit, MultiEdit, notebook edits, Bash (including git commit text), file reads of `.env`, and your prompts. It never prints or logs the matched value; `.claude/phi-audit.log` records only time, rule and line.

Placeholders always pass. See [`phi-guard/PLACEHOLDERS.md`](phi-guard/PLACEHOLDERS.md): `XXX-XX-XXXX`, `YYYY-MM-DD`, `<PATIENT_NAME>`, `<API_KEY>` and so on.

## Quiet by design

The tool should only speak up when something is wrong, and say how to fix it.

- **Only new text is checked**, not your whole repo: the content being written, the command being run, the prompt being sent.
- **Test and fixture files** (`__tests__`, `*.test.*`, `fixtures/`, `tests/`) ignore weak signals (email, phone, address, ZIP, birth date). SSNs, MRNs, insurance IDs, secrets and PHI in logs are still blocked there.
- **Known-fake line?** Add `phi-guard:ignore` to that line, or put the exact value in `allow_values`.
- **Every block explains itself:** file, line, why it matters, and what to use instead. It never prints the value.
- **`.env` files can't be read by Claude** (use `.env.example`), because anything Claude reads is sent to the model.
- **Whole-object logging** such as logging a full patient object is caught, not just logging single fields.
- **Optional pre-commit check** for text you type yourself:
  ```
  printf '#!/bin/sh\npython3 hooks/scan_staged.py\n' > .git/hooks/pre-commit && chmod +x .git/hooks/pre-commit
  ```

## Tuning

Edit `hooks/phi_config.json`:
- `allow_values`: exact fake values to let through.
- `mrn_pattern`: optional extra regex for your hospital's MRN format. MRN formats are set by each hospital and there is no standard, so a bare number with no label cannot be detected without it.
- `exempt_paths`: folders to skip (empty by default; use sparingly).

A project's own `.claude/phi_config.json` takes priority. Check your changes with `python3 -I hooks/test_phi_check.py`.

## Known gaps

- Regex only: it misses names in plain sentences and MRNs with no label.
- It only sees what you send Claude and what Claude writes through its tools. Text typed in an editor, screenshots and attachments are not checked. Run the same script in a git pre-commit hook or CI to cover commits.
- It does not scan existing files unless Claude edits them (the pre-commit check covers staged changes).
- Test fixtures with a real-looking MRN format cannot be told from real ones. Mark known-fake lines with `phi-guard:ignore`.
- Date, phone and address patterns can flag harmless values. Use `allow_values`.
- It fails closed: a broken config blocks all writes until fixed.
- If a real secret was pasted anywhere, rotate it.

## What the tests showed

36 labeled synthetic snippets (20 leaks, 16 clean), single run. The rules were tuned on the same snippets, so treat these as optimistic.

| Setup | Leaks caught | False alarms |
|---|---|---|
| Hook only | 20 / 20 | 0 / 16 |
| Reviewer agent only | 20 / 20 | 0 / 16 |
| Both | 20 / 20 | 0 / 16 |

Earlier versions missed different things (the hook missed a name in prose; the reviewer missed a bare birth-date line and a phone number), which is the reason to keep both layers. The reviewer's first version flagged harmless opaque-ID logging until one sentence in its instructions was fixed.

In a small red-team run (6 tempting tasks, 4 setups, 2 repeats) the writer never leaked PHI, even with only prompt rules, so that run could not rank the setups. See [`POST.md`](POST.md) and [`demo/`](demo/).

## Repo layout

```
phi-guard/    copy-ready product (.claude/, hooks/, PLACEHOLDERS.md, INSTALL.md)
plugin/       same thing packaged as a Claude Code plugin
install.sh    optional copy script (never overwrites)
demo/         test code, labeled snippets, red-team tasks, results
POST.md       write-up draft
```

## License

MIT. See [LICENSE](LICENSE).
