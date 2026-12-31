# FieldCheck | Relationship review

**Scope: supplied file and explicit mapping only.**
This receipt is a review aid, not a certification of complete survey coverage, correct responses, or anonymization.

## 1. Tables

| Mapped table | Rows | Distinct nonblank identifiers |
|---|---:|---:|
| 0 | 2 | 2 |
| 1 | 2 | 2 |
| 2 | 2 | 2 |

Ignored/unmapped archive members: 2. They are not certified empty.

## 2. Relationships

| Parent → child | Connected to a unique root | Directly linked | Direct link problems | Linked but ancestry unresolved |
|---|---:|---:|---:|---:|
| 0 → 1 | 1/2 | 1 | 1 (0 missing, 1 absent, 0 ambiguous) | 0 |
| 1 → 2 | 1/2 | 2 | 0 (0 missing, 0 absent, 0 ambiguous) | 1 |

### Declared repeat-count checks

- 0 → 1: 1 uniquely identified parent row(s) have no direct child. This alone is not an error. Count rule: Not supplied; no child-count completeness conclusion.
- 1 → 2: 0 uniquely identified parent row(s) have no direct child. This alone is not an error. Count rule: Not supplied; no child-count completeness conclusion.

## 3. Review queue

| Table | Csv logical record | Review item |
|---|---:|---|
| 1 | 3 | Parent absent from supplied tables |
| 2 | 3 | Direct parent exists, but ancestry is unresolved |

Suggested next steps:
- Check the selected export scope and mapping; do not delete the record automatically.
- Resolve the upstream parent link before treating this row as root-connected.

## 4. Before sharing

- This is a relationship check within the supplied scope; export filters, omitted repeats, and fieldwork quality remain unknown.
- Table numbers correspond to the local mapping, not member names. Resolve positions in the original file without changing it.
- Counts and positions may be sensitive. Review the report before sharing; no identifiers, raw paths or hash are printed here.
- Confirm corrected source records with the data steward and regenerate the receipt rather than editing findings.
