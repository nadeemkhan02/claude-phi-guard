# phi-guard (demo)

Keeps PHI out of AI-written healthcare code with three layers: a `writer` agent (synthetic data only), a read-only `reviewer` agent (PASS/FAIL with file:line), and a deterministic hook that blocks PHI-shaped text on every write.

Use: `/phi-guard:review-phi build a FHIR Patient lookup`.

Tune per project: copy `hooks/phi_config.json` to `<your project>/.claude/phi_config.json` and edit `mrn_pattern`, `allow_values`, `exempt_paths`. Blocks are logged (rule and line only) to `<your project>/.claude/phi-audit.log`.

Demo only, synthetic data. Regex misses names in prose; the reviewer misses other things. Not a HIPAA compliance guarantee.
