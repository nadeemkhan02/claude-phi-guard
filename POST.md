# One agent or prompt shouldn't be the only thing keeping PHI out of AI-written code
(DRAFT. Synthetic data only. No HIPAA-compliance claim.)

## Setup
Writer agent, read-only reviewer, coordinator loop (cap 3), PreToolUse hook. Four setups compared.

## Early result (hook only, 36 labeled synthetic snippets)
- Detection 19/20 (95%), false positives 1/16 (6%), cost $0, ~0 s.
- Miss: a name plus birth date in free-text PR prose (regex can't recognise names).
- False positive: a deliberately synthetic placeholder date.

## Snippet test (36 labeled synthetic snippets, single run, real reviewer agent)
| Setup | Detected | False pos. | Cost |
|---|---|---|---|
| Hook only | 20/20 | 0/16 | $0 |
| Reviewer agent only (first version) | 19/20 | 2/16 | $1.32 |
| Reviewer agent only (after one wording fix) | 20/20 | 0/16 | $1.33 |
| Reviewer + hook | 20/20 | 0/16 | $1.33 |

- Earlier, simpler versions each missed different things (hook: a name in prose; reviewer: a bare birth-date line and a phone number), which is why both layers are kept.
- The reviewer's first version flagged harmless opaque-ID logging; one sentence in its instructions fixed it. Rules were tuned on these same snippets, so treat 20/20 as optimistic. One run only.

## Pending: red-team results
TODO after live runs.

## Takeaway
Deterministic checks win on fixed formats; LLM review wins on context and free text. Use both, and test where each fails.
