# FieldCheck | Relationship review

**Scope: supplied file and explicit mapping only.**
This receipt is a review aid, not a certification of complete survey coverage, correct responses, or anonymization.

## 1. Tables

| Mapped table | Rows | Distinct nonblank identifiers |
|---|---:|---:|
| 0 | 3 | 3 |
| 1 | 4 | 4 |
| 2 | 5 | 5 |

Ignored/unmapped worksheets: 0. They are not certified empty.

## 2. Relationships

| Parent → child | Connected to a unique root | Directly linked | Direct link problems | Linked but ancestry unresolved |
|---|---:|---:|---:|---:|
| 0 → 1 | 3/4 | 3 | 1 (0 missing, 1 absent, 0 ambiguous) | 0 |
| 1 → 2 | 3/5 | 4 | 1 (0 missing, 1 absent, 0 ambiguous) | 1 |

### Declared repeat-count checks

- 0 → 1: 1 uniquely identified parent row(s) have no direct child. This alone is not an error. Count rule: 3 matched; 0 mismatched; 0 not evaluable.
- 1 → 2: 1 uniquely identified parent row(s) have no direct child. This alone is not an error. Count rule: 3 matched; 0 mismatched; 1 not evaluable.

## 3. Review queue

| Table | Worksheet row | Review item |
|---|---:|---|
| 1 | 5 | Declared count cannot be evaluated (repeat table 2) |
| 1 | 5 | Parent absent from supplied tables |
| 2 | 5 | Direct parent exists, but ancestry is unresolved |
| 2 | 6 | Parent absent from supplied tables |

Suggested next steps:
- Check the declared count, parent identifier and ancestry.
- Check the selected export scope and mapping; do not delete the record automatically.
- Resolve the upstream parent link before treating this row as root-connected.

## 4. Before sharing

- This is a relationship check within the supplied scope; export filters, omitted repeats, and fieldwork quality remain unknown.
- Table numbers correspond to the local mapping, not member names. Resolve positions in the original file without changing it.
- Counts and positions may be sensitive. Review the report before sharing; no identifiers, raw paths or hash are printed here.
- Confirm corrected source records with the data steward and regenerate the receipt rather than editing findings.
