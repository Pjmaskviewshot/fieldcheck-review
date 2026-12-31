**Explicit value-rule disposition: VALUE RULE REVIEW REQUIRED. Relationship findings and scope are separate.**

# FieldCheck | Repeat integrity review

**Disposition:** NO FLAGGED FINDINGS IN MAPPED INPUT  
**Coverage:** UNKNOWN — no fieldwork or data certification.  
**Decision:** Data steward review before analysis; no automated corrections.

## Executive summary

| Measure | Result |
|---|---:|
| Mapped tables | 2 |
| Root rows | 5 |
| Repeat rows across mapped tables | 2 |
| Finding occurrences | 0 |
| P1 — identifier and direct link checks | 0 |
| P2 — ancestry and declared count follow-up | 0 |

Finding occurrences can overlap on a row; these are not unique people or incidents.
A parent without repeat rows can be legitimate; check an explicitly collected expected count and export scope before inferring a problem.

## Triage queue

P1 reviews foundational identifiers/direct links before interpreting dependent P2 findings. Priorities indicate review order, not severity or culpability.

No flagged findings in the selected tables. This is not a full-data pass.

## Correction and recheck checklist

- [ ] Confirm mapping and export filters/version with the authorized data steward.
- [ ] Locate flagged rows in the original export using local table mapping and row positions.
- [ ] Verify genuine source corrections with the data steward; do not edit the report or delete rows automatically.
- [ ] Re-export under deliberately equivalent settings; run the same mapping and compare aggregate results.
- [ ] Review any new, remaining or apparently reduced findings; scope and individual resolutions still require human evidence.

Keep source files and mapping private. Counts and positions can still be sensitive. No raw IDs or input hashes are printed here.

## Technical relationship detail

# FieldCheck | Relationship review

**Scope: supplied file and explicit mapping only.**
This receipt is a review aid, not a certification of complete survey coverage, correct responses, or anonymization.

## 1. Tables

| Mapped table | Rows | Distinct nonblank identifiers |
|---|---:|---:|
| 0 | 5 | 5 |
| 1 | 2 | 2 |

Ignored/unmapped archive members: 0. They are not certified empty.

## 2. Relationships

| Parent → child | Connected to a unique root | Directly linked | Direct link problems | Linked but ancestry unresolved |
|---|---:|---:|---:|---:|
| 0 → 1 | 2/2 | 2 | 0 (0 missing, 0 absent, 0 ambiguous) | 0 |

### Declared repeat-count checks

- 0 → 1: 3 uniquely identified parent row(s) have no direct child. This alone is not an error. Count rule: Not supplied; no child-count completeness conclusion.

## 3. Review queue

No flagged findings in the selected tables. This is not a full-data pass.

## 4. Before sharing

- This is a relationship check within the supplied scope; export filters, omitted repeats, and fieldwork quality remain unknown.
- Table numbers correspond to the local mapping, not member names. Resolve positions in the original file without changing it.
- Counts and positions may be sensitive. Review the report before sharing; no identifiers, raw paths or hash are printed here.
- Confirm corrected source records with the data steward and regenerate the receipt rather than editing findings.

## Explicit value-rule review

Only the local rule file was applied. Unknown is not a pass; not applicable means the configured condition was false. These rules are not XLSForm skip logic or full form validation.

| Rule | Table | Check | Conditional | Pass | Fail | Unknown | Not applicable |
|---:|---:|---|---|---:|---:|---:|---:|
| 0 | 0 | required | yes | 2 | 1 | 1 | 1 |
| 1 | 0 | allowed | no | 3 | 1 | 1 | 0 |
| 2 | 0 | numeric_range | yes | 1 | 1 | 2 | 1 |
| 3 | 0 | unique | no | 0 | 4 | 1 | 0 |
| 4 | 1 | numeric_range | no | 1 | 1 | 0 | 0 |

Finding occurrences (failed or unknown): 13. Not distinct people.

| Table | CSV logical record | Rule | Status | Review reason |
|---:|---:|---:|---|---|
| 0 | 2 | 3 | FAIL | Same normalized value occurs more than once |
| 0 | 3 | 0 | FAIL | Required value missing |
| 0 | 3 | 1 | FAIL | Value outside configured choices |
| 0 | 3 | 2 | UNKNOWN | Blank value; check applicability/required rule |
| 0 | 3 | 3 | FAIL | Same normalized value occurs more than once |
| 0 | 4 | 3 | FAIL | Same normalized value occurs more than once |
| 0 | 5 | 0 | UNKNOWN | Condition cannot be evaluated; do not infer skip or missing |
| 0 | 5 | 2 | UNKNOWN | Condition cannot be evaluated; do not infer skip or missing |
| 0 | 5 | 3 | UNKNOWN | Blank value; check applicability/required rule |
| 0 | 6 | 1 | UNKNOWN | Blank value; check applicability/required rule |
| 0 | 6 | 2 | FAIL | Not a supported plain decimal number |
| 0 | 6 | 3 | FAIL | Same normalized value occurs more than once |
| 1 | 3 | 4 | FAIL | Outside configured numeric limits |

Rule and table ordinals refer to your private configuration; no column names, input values, identifiers, condition literals or range boundaries are printed. Keep the rule file private.
