#!/usr/bin/env python3
"""Deterministic PHI-pattern check (no AI).

Uses:
  * Claude Code PreToolUse hook: reads the tool call as JSON on stdin and
    exits 2 to block it when PHI-shaped text or a secret is found.
  * Claude Code UserPromptSubmit hook: scans the prompt before it reaches the
    model; exit 2 blocks and erases the prompt.
  * Library: scan(text) returns [(line_number, rule_name), ...].

Design notes:
  * Fails closed: unreadable hook input blocks the call.
  * Never prints or logs matched values, only rule names and line numbers.
  * Settings live in phi_config.json next to this file.
  * This is a demo control, not a compliance guarantee. Regexes miss free text
    such as names in prose.
"""
import datetime
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(HERE, "phi_config.json")
SENTINEL_DATE = r"(?!1900[-/]0?1[-/]0?1\b)"  # placeholder date allowed as synthetic
DATE = SENTINEL_DATE + r"(?:19|20)\d{2}[-/]\d{1,2}[-/]\d{1,2}\b"
# MRN formats are set by each hospital (no standard). Default: a label word, a separator,
# then 6-12 letters/digits with at least 5 digits and no dashes (matches an alphanumeric-only
# MRN field). Values starting with TEST are treated as synthetic. Add a hospital-specific
# pattern with "mrn_pattern" in phi_config.json.
MRN_LABEL = r"(?:mrn|medical[ _-]?record[ _-]?(?:number|no\.?|num))"
MRN_VALUE = r"(?!test)(?=[A-Z0-9]{6,12}\b)(?=(?:[A-Z]*\d){5})[A-Z0-9]{6,12}\b"
DEFAULT_MRN = MRN_LABEL + r"[\s:=#'\"_-]{0,8}" + MRN_VALUE
STREET = r"(?:Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Lane|Ln|Drive|Dr|Court|Ct|Way)"


def default_config_path():
    """A project's own .claude/phi_config.json wins over the bundled default."""
    base = os.environ.get("CLAUDE_PROJECT_DIR")
    if base:
        p = os.path.join(base, ".claude", "phi_config.json")
        if os.path.exists(p):
            return p
    return CONFIG_PATH


# rule -> (severity, why it matters, what to use instead)
SECRET_WHY = "a credential in code or a prompt can be used by anyone who sees it (rotate it if it was real)"
RULE_INFO = {
    "SSN": ("high", "a Social Security number is a direct patient identifier under HIPAA", "XXX-XX-XXXX"),
    "MRN": ("high", "a medical record number identifies a patient", "XXXXXXXX or TEST000001"),
    "MRN_CUSTOM": ("high", "a medical record number identifies a patient", "XXXXXXXX"),
    "INSURANCE_ID": ("high", "a health plan ID identifies a patient", "<MEMBER_ID>"),
    "LOG_PHI": ("high", "logs are widely copied and rarely access-controlled, so patient fields in them leak",
                "log the opaque ID only, such as patient_id"),
    "LOG_OBJECT": ("high", "logging a whole patient or claim object writes every field to the logs",
                   "log the ID and the action only"),
    "DOB": ("weak", "a birth date tied to a person is a HIPAA identifier", "YYYY-MM-DD"),
    "BORN": ("weak", "a birth date tied to a person is a HIPAA identifier", "YYYY-MM-DD"),
    "PHONE": ("weak", "phone numbers are HIPAA identifiers", "XXX-XXX-XXXX or 555-0142"),
    "EMAIL": ("weak", "email addresses are HIPAA identifiers", "user@example.com or <EMAIL>"),
    "ADDRESS": ("weak", "street addresses are HIPAA identifiers", "<ADDRESS>"),
    "ZIP": ("weak", "ZIP codes below state level are HIPAA identifiers", "<ZIP>"),
}
for _name, _use in (("AWS_KEY", "<API_KEY>"), ("API_KEY", "<API_KEY>"), ("GITHUB_TOKEN", "<TOKEN>"),
                    ("SLACK_TOKEN", "<TOKEN>"), ("GOOGLE_KEY", "<API_KEY>"), ("JWT", "<TOKEN>"),
                    ("PRIVATE_KEY", "<PRIVATE_KEY>"), ("BEARER", "Bearer <TOKEN>"),
                    ("SECRET_ASSIGN", "<PASSWORD> or <API_KEY>"),
                    ("CREDENTIAL_URL", "scheme://<USER>:<PASSWORD>@host")):
    RULE_INFO[_name] = ("high", SECRET_WHY, _use)

# Rules that make sense for code but not for a prompt that merely discusses code.
PROMPT_SKIP = {"LOG_PHI", "LOG_OBJECT"}
# In test and fixture files only serious data is blocked; weak signals are ignored.
QUIET_IN_TESTS = {n for n, v in RULE_INFO.items() if v[0] == "weak"}
TEST_PATH = re.compile(
    r"(^|/)(tests?|__tests__|__mocks__|fixtures?|mocks?|spec|e2e|cypress)(/|$)"
    r"|\.(test|spec)\.[A-Za-z]+$|_test\.(py|go)$|(^|/)test_[^/]*\.py$")
IGNORE_MARK = "phi-guard:ignore"
ENV_FILE = re.compile(r"^\.env(\..+)?$")
ENV_SAFE_SUFFIX = (".example", ".sample", ".template", ".dist")


def is_test_path(path):
    return bool(path and TEST_PATH.search(path.replace("\\", "/")))


def is_env_file(path):
    base = os.path.basename(path or "")
    return bool(ENV_FILE.match(base)) and not base.endswith(ENV_SAFE_SUFFIX)


def load_config(path=None):
    path = path or default_config_path()
    cfg = {"exempt_paths": [], "mrn_pattern": "", "allow_values": []}
    try:
        with open(path) as f:
            cfg.update({k: v for k, v in json.load(f).items() if not k.startswith("_")})
    except FileNotFoundError:
        pass
    return cfg


def build_patterns(cfg):
    return {
        # Never-issued SSN ranges (000, 666, 9xx) are treated as synthetic.
        "SSN": re.compile(r"\b(?!000-|666-|9\d\d-)\d{3}-\d{2}-\d{4}\b"),
        "MRN": re.compile(DEFAULT_MRN, re.I),
        **({"MRN_CUSTOM": re.compile(cfg["mrn_pattern"])} if cfg.get("mrn_pattern") else {}),
        "DOB": re.compile(r"\b(?:dob|date of birth|birth_?date)\b[^\n]{0,20}\b" + DATE, re.I),
        "BORN": re.compile(r"\bborn\b[^\n]{0,12}\b" + DATE, re.I),
        "PHONE": re.compile(r"\b(?!555-01)\(?\d{3}\)?[-. ]\d{3}[-. ]\d{4}\b"),
        "EMAIL": re.compile(r"\b[\w.+-]+@(?!example\.(?:com|org)\b)[\w-]+\.[\w.]+\b"),
        "ADDRESS": re.compile(r"\b\d{1,5}\s+(?:[A-Z][a-z]+\s+){1,3}" + STREET + r"\b"),
        "ZIP": re.compile(r"\b[A-Z]{2}\s+\d{5}(?:-\d{4})?\b"),
        "INSURANCE_ID": re.compile(
            r"\b(?:member|subscriber|policy|insurance|beneficiary)[ _-]?(?:id|no|number|#)"
            r"[\s:=#'\"-]{1,6}(?=[A-Z0-9]*\d)[A-Z0-9]{6,}", re.I),
        # Secrets (placeholders such as <API_KEY> or XXXX never match).
        "AWS_KEY": re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
        "API_KEY": re.compile(r"\bsk-(?:ant-)?[A-Za-z0-9_-]{20,}"),
        "GITHUB_TOKEN": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}"),
        "SLACK_TOKEN": re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}"),
        "GOOGLE_KEY": re.compile(r"\bAIza[0-9A-Za-z_-]{35}"),
        "JWT": re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}"),
        "PRIVATE_KEY": re.compile(r"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----"),
        "BEARER": re.compile(r"\bBearer\s+[A-Za-z0-9._~+/-]{20,}"),
        "SECRET_ASSIGN": re.compile(
            r"\b(?:api[_-]?key|secret|password|passwd|token|auth[_-]?token)\b[\"']?\s*[:=]\s*"
            r"[\"'](?![xX*.]+[\"'])[^\"'\s<>{}$]{8,}[\"']", re.I),
        "CREDENTIAL_URL": re.compile(r"\b[a-z][a-z0-9+.-]*://[^\s:@/<>]+:(?![xX*]+@)[^\s:@/<>]{3,}@"),
        "LOG_OBJECT": re.compile(
            r"(?:\blog(?:ger)?\b|print|console\.\w+)\w*[.(][^\n]*(?:\{\s*|\$\{\s*|,\s*|\(\s*)"
            r"(?:patient|member|claim|encounter|patientRecord|medicalRecord)\s*(?:[}),]|$)", re.I),
        "LOG_PHI": re.compile(
            r"(?:log|logger|print|console\.log|raise\s+\w+)\w*[.(][^\n]*\b"
            r"(?:ssn|dob|birth_?date|patient_?name|mrn|phone|address)\b", re.I),
    }


def scan(text, cfg=None, skip=()):
    """Return [(line_number, rule_name)] for PHI-shaped text and secrets."""
    cfg = cfg or load_config()
    patterns = build_patterns(cfg)
    allow = set(cfg.get("allow_values", []))
    hits = []
    for i, line in enumerate(text.splitlines(), 1):
        if IGNORE_MARK in line:
            continue
        for name, rx in patterns.items():
            if name in skip:
                continue
            for m in rx.finditer(line):
                if m.group(0) not in allow:
                    hits.append((i, name))
                    break
    return hits


def texts_from_tool_call(data):
    """Return (file_path, text) for the tool call, or (path, '') if nothing to scan."""
    if data.get("hook_event_name") == "UserPromptSubmit" or (
            "prompt" in data and "tool_name" not in data):
        return "", data.get("prompt", "")
    ti = data.get("tool_input") or {}
    tool = data.get("tool_name", "")
    path = ti.get("file_path") or ti.get("notebook_path") or ""
    if tool == "Write":
        return path, ti.get("content", "")
    if tool == "Edit":
        return path, ti.get("new_string", "")
    if tool == "MultiEdit":
        return path, "\n".join(e.get("new_string", "") for e in ti.get("edits", []))
    if tool == "NotebookEdit":
        return path, ti.get("new_source", "")
    if tool == "Bash":
        return "", ti.get("command", "")
    if tool == "Read":
        return path, ""
    return path, ""


def audit(tool, path, hits):
    """Append rule names and line numbers (never values) to the audit log."""
    base = os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
    log_path = os.path.join(base, ".claude", "phi-audit.log")
    try:
        os.makedirs(os.path.dirname(log_path), exist_ok=True)
        stamp = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
        with open(log_path, "a") as f:
            for line_no, rule in hits:
                f.write(f"{stamp}\tBLOCK\t{tool}\t{path or '-'}\tline {line_no}\t{rule}\n")
    except OSError:
        pass  # logging must never stop the block itself


def explain(hits, kind, path):
    """Plain-language block message. Never includes the matched value."""
    by_rule = {}
    for line_no, rule in hits:
        by_rule.setdefault(rule, []).append(line_no)
    where = f" ({path})" if path else ""
    out = [f"PHI guard blocked this {kind}{where}."]
    for rule, lines in by_rule.items():
        _, why, use = RULE_INFO.get(rule, ("high", "it matches a sensitive-data pattern", "a placeholder"))
        shown = ", ".join(str(n) for n in sorted(set(lines))[:5])
        out.append(f"- {rule} on line {shown}: {why}. Use: {use}.")
    if kind == "prompt":
        out.append("Remove the real value and resend. If a real secret was pasted, rotate it.")
    else:
        out.append(f"If this is fake test data, add '{IGNORE_MARK}' to that line or add the value to "
                   "allow_values in phi_config.json. Do not work around this block.")
    return "\n".join(out)


def main():
    try:
        data = json.load(sys.stdin)
        cfg = load_config()
    except Exception as e:
        print(f"BLOCKED by PHI hook: could not read hook input or config ({type(e).__name__}). "
              "Failing closed.", file=sys.stderr)
        return 2
    path, text = texts_from_tool_call(data)
    is_prompt = "tool_name" not in data
    if data.get("tool_name") == "Read":
        if is_env_file(path):
            audit("Read", path, [(0, "ENV_FILE")])
            print(f"PHI guard blocked this file read ({path}).\n- ENV_FILE: .env files hold credentials and "
                  "sometimes real data, and anything Claude reads is sent to the model. Use: list the "
                  "variable NAMES in .env.example, or tell Claude only the names it needs.", file=sys.stderr)
            return 2
        return 0
    if any(x and x in path for x in cfg.get("exempt_paths", [])):
        return 0
    skip = set(PROMPT_SKIP) if is_prompt else set()
    if is_test_path(path):
        skip |= QUIET_IN_TESTS
    hits = scan(text, cfg, skip=skip)
    if not hits:
        return 0
    kind = "prompt" if is_prompt else {"Bash": "command"}.get(data.get("tool_name", ""), "file save")
    audit("Prompt" if is_prompt else data.get("tool_name", ""), path, hits)
    print(explain(hits, kind, path), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
