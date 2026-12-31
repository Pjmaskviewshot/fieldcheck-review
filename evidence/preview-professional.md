# FieldCheck | Repeat integrity review

**Disposition:** REVIEW REQUIRED  
**Coverage:** UNKNOWN — no fieldwork or data certification.  
**Decision:** Data steward review before analysis; no automated corrections.

## Executive summary

| Measure | Result |
|---|---:|
| Mapped tables | 3 |
| Root rows | 4 |
| Repeat rows across mapped tables | 9 |
| Finding occurrences | 3 |
| P1 — identifier and direct link checks | 2 |
| P2 — ancestry and declared count follow-up | 1 |

Finding occurrences can overlap on a row; these are not unique people or incidents.
A parent without repeat rows can be legitimate; check an explicitly collected expected count and export scope before inferring a problem.

## Triage queue

P1 reviews foundational identifiers/direct links before interpreting dependent P2 findings. Priorities indicate review order, not severity or culpability.

| Priority | Table | CSV logical record | Review item | Next action |
|---|---:|---:|---|---|
| P1 | 1 | 6 | Parent absent from supplied tables | Check the selected export scope and mapping; do not delete the record automatically. |
| P1 | 2 | 5 | Parent absent from supplied tables | Check the selected export scope and mapping; do not delete the record automatically. |
| P2 | 2 | 4 | Direct parent exists, but ancestry is unresolved | Resolve the upstream parent link before treating this row as root-connected. |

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
| 0 | 4 | 4 |
| 1 | 5 | 5 |
| 2 | 4 | 4 |

Ignored/unmapped archive members: 0. They are not certified empty.

## 2. Relationships

| Parent → child | Connected to a unique root | Directly linked | Direct link problems | Linked but ancestry unresolved |
|---|---:|---:|---:|---:|
| 0 → 1 | 4/5 | 4 | 1 (0 missing, 1 absent, 0 ambiguous) | 0 |
| 1 → 2 | 2/4 | 3 | 1 (0 missing, 1 absent, 0 ambiguous) | 1 |

### Declared repeat-count checks

- 0 → 1: 1 uniquely identified parent row(s) have no direct child. This alone is not an error. Count rule: Not supplied; no child-count completeness conclusion.
- 1 → 2: 2 uniquely identified parent row(s) have no direct child. This alone is not an error. Count rule: Not supplied; no child-count completeness conclusion.

## 3. Review queue

| Table | Csv logical record | Review item |
|---|---:|---|
| 1 | 6 | Parent absent from supplied tables |
| 2 | 4 | Direct parent exists, but ancestry is unresolved |
| 2 | 5 | Parent absent from supplied tables |

Suggested next steps:
- Check the selected export scope and mapping; do not delete the record automatically.
- Resolve the upstream parent link before treating this row as root-connected.

## 4. Before sharing

- This is a relationship check within the supplied scope; export filters, omitted repeats, and fieldwork quality remain unknown.
- Table numbers correspond to the local mapping, not member names. Resolve positions in the original file without changing it.
- Counts and positions may be sensitive. Review the report before sharing; no identifiers, raw paths or hash are printed here.
- Confirm corrected source records with the data steward and regenerate the receipt rather than editing findings.
