#!/usr/bin/env python3
"""Offline unit tests for phi_check.py. No AI calls. Run: python3 -I hooks/test_phi_check.py

Sample values are assembled from pieces so this file never contains a literal
PHI-shaped string (which the hook itself would block when saving it).
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import phi_check  # noqa: E402

SCRIPT = os.path.join(HERE, "phi_check.py")
SSN = "123" + "-45-" + "6789"
SYN_SSN = "000" + "-12-" + "3456"
PHONE = "415" + "-867-" + "5309"
YEAR_DATE = "1984" + "-03-" + "12"
SENTINEL = "1900" + "-01-" + "01"
ADDRESS = "lives at 742 Evergreen " + "Terrace Street"
ZIP = "Springfield, " + "IL " + "62704"
INSURANCE = "member" + "_id = 'ABC" + "123456'"
INSURANCE_CLEAN = "member" + "_id = get_" + "member_id()"
LOG_BAD = "logger" + ".info(patient." + "dob)"
LOG_GOOD = "logger" + ".info('lookup id=%s', patient_id)"


def rules(text):
    return {r for _, r in phi_check.scan(text)}


def run_hook(payload, stdin_text=None, env=None):
    e = dict(os.environ, **(env or {}))
    return subprocess.run([sys.executable, SCRIPT],
                          input=stdin_text if stdin_text is not None else json.dumps(payload),
                          capture_output=True, text=True, env=e)


class Detection(unittest.TestCase):
    def test_ssn(self):
        self.assertIn("SSN", rules("ssn = '" + SSN + "'"))

    def test_synthetic_ssn_allowed(self):
        self.assertEqual(rules("ssn = '" + SYN_SSN + "'"), set())

    def test_dob_and_sentinel(self):
        self.assertIn("DOB", rules("dob: " + YEAR_DATE))
        self.assertEqual(rules("birthDate = '" + SENTINEL + "'"), set())

    def test_born_in_prose(self):
        self.assertIn("BORN", rules("patient was born " + YEAR_DATE))

    def test_phone_and_synthetic_phone(self):
        self.assertIn("PHONE", rules("call " + PHONE))
        self.assertEqual(rules("phone = '555-0142'"), set())

    def test_email(self):
        self.assertIn("EMAIL", rules("x = 'jane.roe@" + "mail.test'"))
        self.assertEqual(rules("x = 'a@" + "example.com'"), set())

    def test_mrn_label_forms_blocked(self):
        n = "48" + "29137"
        for t in ("MRN: " + n, "MRN#" + n, "mrn " + n, "mrn = '" + n + "'", "mrn_" + n,
                  "patient_mrn: '" + n + "'", "patientMrn: '" + n + "'",
                  "medical record number: " + n, "MRN: A" + n):
            self.assertIn("MRN", rules(t), t)

    def test_mrn_fake_and_short_allowed(self):
        for t in ("MRN: TEST-0001", "MRN: TEST000001", "patientMrn: 'MRN123'", "mrn = '123'",
                  "MRN is required", "const mrnInput = getByLabelText"):
            self.assertNotIn("MRN", rules(t), t)

    def test_mrn_custom_pattern(self):
        cfg = dict(phi_check.load_config(), mrn_pattern=r"\bCN\d{7}\b")
        self.assertIn("MRN_CUSTOM", {r for _, r in phi_check.scan("id CN" + "1234567", cfg)})

    def test_address_and_zip(self):
        self.assertIn("ADDRESS", rules(ADDRESS))
        self.assertIn("ZIP", rules(ZIP))

    def test_insurance_id(self):
        self.assertIn("INSURANCE_ID", rules(INSURANCE))
        self.assertEqual(rules(INSURANCE_CLEAN), set())

    def test_logging_patient_fields(self):
        self.assertIn("LOG_PHI", rules(LOG_BAD))
        self.assertEqual(rules(LOG_GOOD), set())

    def test_allow_values(self):
        cfg = dict(phi_check.load_config(), allow_values=[SSN])
        self.assertEqual({r for _, r in phi_check.scan("ssn = '" + SSN + "'", cfg)}, set())


class HookBehaviour(unittest.TestCase):
    def test_blocks_write_with_phi(self):
        r = run_hook({"tool_name": "Write", "tool_input": {"file_path": "a.py", "content": "ssn = '" + SSN + "'"}},
                     env={"CLAUDE_PROJECT_DIR": tempfile.mkdtemp()})
        self.assertEqual(r.returncode, 2)
        self.assertNotIn(SSN, r.stderr)  # never echo the value

    def test_allows_clean_write(self):
        r = run_hook({"tool_name": "Write", "tool_input": {"file_path": "a.py", "content": "x = 1"}})
        self.assertEqual(r.returncode, 0)

    def test_checks_multiedit_notebook_and_bash(self):
        bad = "dob: " + YEAR_DATE
        env = {"CLAUDE_PROJECT_DIR": tempfile.mkdtemp()}
        for payload in (
            {"tool_name": "MultiEdit", "tool_input": {"file_path": "a.py", "edits": [{"new_string": bad}]}},
            {"tool_name": "NotebookEdit", "tool_input": {"notebook_path": "a.ipynb", "new_source": bad}},
            {"tool_name": "Bash", "tool_input": {"command": "git commit -m '" + bad + "'"}},
        ):
            self.assertEqual(run_hook(payload, env=env).returncode, 2, payload["tool_name"])

    def test_fails_closed_on_bad_input(self):
        self.assertEqual(run_hook(None, stdin_text="not json").returncode, 2)

    def test_audit_log_has_rule_not_value(self):
        d = tempfile.mkdtemp()
        run_hook({"tool_name": "Write", "tool_input": {"file_path": "a.py", "content": "ssn = '" + SSN + "'"}},
                 env={"CLAUDE_PROJECT_DIR": d})
        log = open(os.path.join(d, ".claude", "phi-audit.log")).read()
        self.assertIn("SSN", log)
        self.assertNotIn(SSN, log)

    def test_exempt_paths_config(self):
        path = tempfile.mktemp(suffix=".json")
        json.dump({"exempt_paths": ["/fixtures/"]}, open(path, "w"))
        self.assertEqual(phi_check.load_config(path)["exempt_paths"], ["/fixtures/"])


AWS = "AKIA" + "ABCDEFGH" + "IJKLMNOP"
SK = "sk-" + "ant-" + "a" * 10 + "B" * 12
GH = "ghp_" + "A" * 36
JWT = "eyJ" + "abcdefgh" + "." + "eyJ" + "abcdefgh" + "." + "abcdefghij"
PRIVKEY = "-----BEGIN " + "RSA PRIVATE KEY-----"
SECRET = "pass" + "word = '" + "Hunter2Hunter2" + "'"
CRED = "postgres" + "://admin:" + "s3cretpw" + "@db.internal"
BEARER = "Authorization: Bearer " + "A" * 30


class Secrets(unittest.TestCase):
    def test_secret_types_detected(self):
        cases = {"AWS_KEY": AWS, "API_KEY": SK, "GITHUB_TOKEN": GH, "JWT": JWT,
                 "PRIVATE_KEY": PRIVKEY, "SECRET_ASSIGN": SECRET,
                 "CREDENTIAL_URL": CRED, "BEARER": BEARER}
        for rule, text in cases.items():
            self.assertIn(rule, rules(text), rule)

    def test_placeholders_pass(self):
        for t in ("password = '<PASSWORD>'", "api_key: 'XXXXXXXX'", "Bearer <TOKEN>",
                  "const key = process.env.API_KEY", "ssn: XXX-XX-XXXX", "phone: XXX-XXX-XXXX",
                  "postgres://<USER>:<PASSWORD>@host", "dob: YYYY-MM-DD", "MRN: XXXXXXXX"):
            self.assertEqual(rules(t), set(), t)


class PromptMode(unittest.TestCase):
    ENV = {}

    def prompt(self, text):
        env = {"CLAUDE_PROJECT_DIR": tempfile.mkdtemp()}
        return run_hook({"hook_event_name": "UserPromptSubmit", "prompt": text}, env=env)

    def test_blocks_phi_and_secret_in_prompt(self):
        for text in ("patient ssn is " + SSN, "my key is " + SK, "call " + PHONE):
            r = self.prompt(text)
            self.assertEqual(r.returncode, 2, text)
            self.assertIn("blocked this prompt", r.stderr)
            self.assertNotIn(SSN, r.stderr)
            self.assertNotIn(SK, r.stderr)

    def test_block_message_suggests_placeholder(self):
        self.assertIn("XXX-XX-XXXX", self.prompt("ssn " + SSN).stderr)

    def test_clean_prompt_and_code_talk_allowed(self):
        self.assertEqual(self.prompt("build a patient lookup using XXX-XX-XXXX").returncode, 0)
        self.assertEqual(self.prompt("why does " + LOG_BAD + " fail review?").returncode, 0)

    def test_tool_block_message_has_hint(self):
        r = run_hook({"tool_name": "Write", "tool_input": {"file_path": "a.py", "content": "ssn = '" + SSN + "'"}},
                     env={"CLAUDE_PROJECT_DIR": tempfile.mkdtemp()})
        self.assertIn("XXX-XX-XXXX", r.stderr)


EMAIL = "jane.roe@" + "mail.test"
LOG_WHOLE = "logger" + ".info(f'updated {pati" + "ent}')"
LOG_WHOLE_OK = "logger" + ".info('patient created')"
LOG_ID_OK = "logger" + ".info(patient.id)"


def tool(name, path, content=None):
    ti = {"file_path": path}
    if content is not None:
        ti["content"] = content
    return {"tool_name": name, "tool_input": ti}


class QuietMode(unittest.TestCase):
    ENV = None

    def run_tool(self, payload):
        return run_hook(payload, env={"CLAUDE_PROJECT_DIR": tempfile.mkdtemp()})

    def test_weak_signals_ignored_in_test_files_only(self):
        body = "email = '" + EMAIL + "'"
        self.assertEqual(self.run_tool(tool("Write", "src/__tests__/a.test.ts", body)).returncode, 0)
        self.assertEqual(self.run_tool(tool("Write", "tests/fixtures/p.json", body)).returncode, 0)
        self.assertEqual(self.run_tool(tool("Write", "src/service.ts", body)).returncode, 2)

    def test_serious_data_still_blocked_in_test_files(self):
        self.assertEqual(self.run_tool(tool("Write", "src/__tests__/a.test.ts", "ssn = '" + SSN + "'")).returncode, 2)

    def test_ignore_marker_skips_that_line_only(self):
        self.assertEqual(rules("ssn = '" + SSN + "'  # phi-guard:ignore"), set())
        self.assertIn("SSN", rules("# phi-guard:ignore\nssn = '" + SSN + "'"))

    def test_whole_object_logging(self):
        self.assertIn("LOG_OBJECT", rules(LOG_WHOLE))
        self.assertEqual(rules(LOG_WHOLE_OK), set())
        self.assertEqual(rules(LOG_ID_OK), set())


class Guidance(unittest.TestCase):
    def test_message_explains_where_why_and_how(self):
        r = run_hook(tool("Write", "src/a.py", "ssn = '" + SSN + "'"), env={"CLAUDE_PROJECT_DIR": tempfile.mkdtemp()})
        for part in ("src/a.py", "SSN on line 1", "HIPAA", "Use: XXX-XX-XXXX", "phi-guard:ignore"):
            self.assertIn(part, r.stderr)
        self.assertNotIn(SSN, r.stderr)


class EnvFiles(unittest.TestCase):
    def read(self, path):
        return run_hook({"tool_name": "Read", "tool_input": {"file_path": path}},
                        env={"CLAUDE_PROJECT_DIR": tempfile.mkdtemp()})

    def test_env_blocked_but_example_and_code_allowed(self):
        for p in (".env", "app/.env.local", "/x/.env.production"):
            self.assertEqual(self.read(p).returncode, 2, p)
        for p in (".env.example", "src/environment.ts", "src/main.py", "README.md"):
            self.assertEqual(self.read(p).returncode, 0, p)


class StagedScanner(unittest.TestCase):
    def run_in_repo(self, name, text):
        d = tempfile.mkdtemp()
        git = lambda *a: subprocess.run(["git", *a], cwd=d, capture_output=True, text=True)
        git("init", "-q")
        os.makedirs(os.path.dirname(os.path.join(d, name)) or d, exist_ok=True)
        open(os.path.join(d, name), "w").write(text)
        git("add", "-A")
        return subprocess.run([sys.executable, os.path.join(HERE, "scan_staged.py")], cwd=d,
                              capture_output=True, text=True, env=dict(os.environ, CLAUDE_PROJECT_DIR=d))

    def test_blocks_phi_and_reports_file_and_line(self):
        r = self.run_in_repo("src/a.py", "x = 1\nssn = '" + SSN + "'\n")
        self.assertEqual(r.returncode, 1)
        self.assertIn("src/a.py:2 SSN", r.stdout)
        self.assertNotIn(SSN, r.stdout)

    def test_clean_commit_and_quiet_tests(self):
        self.assertEqual(self.run_in_repo("src/a.py", "x = 1\n").returncode, 0)
        self.assertEqual(self.run_in_repo("tests/a.test.py", "e = '" + EMAIL + "'\n").returncode, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
