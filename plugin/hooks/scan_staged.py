#!/usr/bin/env python3
"""Scan staged git changes (added lines only) for PHI and secrets, using phi_check.

Optional pre-commit hook, for what humans type outside Claude. Install in a project:
    printf '#!/bin/sh\npython3 hooks/scan_staged.py\n' > .git/hooks/pre-commit
    chmod +x .git/hooks/pre-commit
Exit 1 blocks the commit. Never prints matched values.
"""
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import phi_check  # noqa: E402


def staged_added_lines():
    out = subprocess.run(["git", "diff", "--cached", "-U0", "--no-color", "--diff-filter=AM"],
                         capture_output=True, text=True).stdout
    rows, path, ln = {}, None, 0
    for line in out.splitlines():
        if line.startswith("+++ b/"):
            path = line[6:]
        elif line.startswith("+++ "):
            path = None
        elif line.startswith("@@"):
            m = re.match(r"@@ -\S+ \+(\d+)", line)
            ln = int(m.group(1)) if m else 0
        elif line.startswith("+") and path:
            rows.setdefault(path, []).append((ln, line[1:]))
            ln += 1
    return rows


def main():
    cfg = phi_check.load_config()
    found = {}
    for path, lines in staged_added_lines().items():
        if any(x and x in path for x in cfg.get("exempt_paths", [])):
            continue
        skip = phi_check.QUIET_IN_TESTS if phi_check.is_test_path(path) else set()
        for n, text in lines:
            for _, rule in phi_check.scan(text, cfg, skip=skip):
                found.setdefault(path, []).append((n, rule))
    if not found:
        return 0
    print("PHI guard blocked this commit. Staged changes look like they contain PHI or secrets:")
    for path, hits in found.items():
        for n, rule in hits[:5]:
            _, why, use = phi_check.RULE_INFO.get(rule, ("high", "it matches a sensitive-data pattern", "a placeholder"))
            print(f"- {path}:{n} {rule}: {why}. Use: {use}.")
    print(f"If this is fake test data, add '{phi_check.IGNORE_MARK}' to that line or add the value to "
          "allow_values in hooks/phi_config.json, then commit again.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
