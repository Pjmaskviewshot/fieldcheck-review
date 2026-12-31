# FieldCheck operator exercise (fictional)

## Goal

A field coordinator has three linked tables (households, repeat roster, visit repeat). Before analysis, identify which records directly link, which are still unresolved through ancestry, and where the source should be checked. Do not treat missing children as mistakes without an explicit count. Supply a brief review queue, not a finding about real people.

## Method A — ordinary spreadsheet/R workflow

In a private copy, normalize each key consistently (trim surrounding whitespace, keep case, use lossless integral identifiers). Obtain the parent key multiplicity for each child (exact equality; an ordinary case-insensitive COUNTIF is insufficient for mixed-case IDs). Use a grouped-match count and left join to distinguish no match, one match and multiple matches. Carry a unique-root flag forward through each repeat level and count only direct matches whose immediate parent is already root-connected. Group children by parent key to check declared counts; make orphan/ambiguous parent counts not evaluable. Save worksheet/CSV record positions, review queues and scope limitations. Don't rely on a merge with multiple matches that duplicates child rows.

Hand-trace the workbook's fictional relationships:

- Roots 1, 2, 3 are each uniquely present. Roster 10 and 11 link to 1, roster 12 links to 2; roster 13 links to absent 99. Root 3 has no roster, and its declared count is zero.
- Visits 101/102 link to roster 10, 103 links to roster 12, 104 links to roster 13 (direct, but unresolved upstream), and 105 refers to absent 999. Direct matches 4 of 5; root-connected 3 of 5.
- The three root count rules match; three roster count rules match, one is not evaluable (orphan roster).
- Review worksheet rows table 1 row 5 (orphan and count rule not evaluable); table 2 row 5 (upstream unresolved), table 2 row 6 (orphan).

Hand-trace ZIP fixture:

- Roots a/b. Roster r1 links to a, r2 is orphan. Visit v1 and v2 each links directly to a roster; only v1 reaches a root. No declared count rule, and b having no roster is not automatically a finding.
- Review logical record 3 in tables 1 (orphan) and 2 (upstream unresolved).

## Method B — the packaged CLI

Use the single command from README with the supplied mapping and then open the Markdown report. The workbook and ZIP report each contained all expected table counts, relationship distinctions and exact findings. The independent fixed expected-answer script `operator_exercise.py` compares these traces via the complete machine receipt and checks that the generated Markdown matches the stored demonstration; recorded results in `verification/EXERCISE.json` include hashes unchanged before/after. As a single reviewer, the number of manual actions favors re-running one mapped command rather than creating spreadsheet joins repeatedly, **but no actual human trial or productivity advantage is established**. The sample subprocess timing is machine-only, not operator time. This is not a test of actual ODK Central.

## Comparison before release

Give a user unfamiliar with the project the fictional fixture, local mapping, task and expected-answer rubric. Ask them to identify four things without seeing answers: distinct parent counts, direct vs root-linked visits, exact problem positions, and whether missing repeat rows prove incomplete fieldwork. Compare completion time, accuracy and privacy of output with their usual spreadsheet workflow, and repeat with a different known fixture. Record consent and feedback separately. Do not pass off assistant simulation as a real customer test.
