# Safe placeholders: what to type instead of real data

Never paste real patient data or real secrets into a prompt, code, tests, logs, commits or PR text.
Describe the shape of the data instead. Placeholders pass every check in this repo.

| Instead of a real... | Type this |
|---|---|
| SSN | `XXX-XX-XXXX` |
| Phone | `XXX-XXX-XXXX` or `555-0142` |
| Email | `user@example.com` or `<EMAIL>` |
| Patient name | `<PATIENT_NAME>` or `Test Patient` |
| Date of birth | `YYYY-MM-DD` or `1900-01-01` |
| MRN | `XXXXXXXX` or `TEST000001` |
| Address / ZIP | `<ADDRESS>` / `<ZIP>` |
| Insurance / member ID | `<MEMBER_ID>` |
| API key / token | `<API_KEY>` / `<TOKEN>` |
| Password | `<PASSWORD>` |
| Connection string | `scheme://<USER>:<PASSWORD>@host` |

## Good vs bad prompts
- Bad: pasting a real record or a real key and asking Claude to "make a test from this".
- Good: "The MRN is 8 characters like XXXXXXXX. Build a lookup that accepts it."

## Need lots of realistic fake data?
Generate it instead of copying production data. An open-source generator such as Synthea creates synthetic FHIR patients. A test file is not safe just because the names were changed.

## If a prompt is blocked
The hook stops the prompt before it reaches Claude and tells you which kind of value it saw. Replace the real value with a placeholder and resend. If a real secret was pasted, rotate it.
