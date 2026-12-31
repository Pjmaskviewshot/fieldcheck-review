# Practical field-data review benchmark

FieldCheck is intended to complement, not replace, collection platforms. The goal is a reproducible, local review of authorized exported records, with explicit data interpretation and privacy-conscious reporting.

## Design inputs

- [Kobo repeat-group export guidance](https://support.kobotoolbox.org/managing_repeat_groups.html): separate repeat worksheets and explicit linkage require careful analysis. FieldCheck checks the supplied structure and flags unresolved ancestry.
- [ODK Central submissions](https://docs.getodk.org/central-submissions/): Central supports review, edits, exports and live analysis. FieldCheck operates on local snapshots without modifying Central or requiring an account.
- [SurveyCTO automated checks](https://docs.surveycto.com/04-monitoring-and-management/02-managing-for-quality/02.monitoring-quality.html): established tools offer monitoring, outlier detection and correction workflows. FieldCheck does not claim equivalent live monitoring or every statistical check.
- [World Bank DIME high-frequency checks](https://dimewiki.worldbank.org/High_Frequency_Checks): researchers should independently reconcile collected observations with the sample and distinguish survey skip logic from actual missing data. FieldCheck supports explicit rule applicability and optional roster receipt on local CSVs.

## Evidence-based acceptance

1. Review an export with nested repeats; locate missing/ambiguous parents and unresolved ancestry without dropping records.
2. Apply deliberately defined values, required fields, ranges, uniqueness and conditional applicability; unknown is not a pass.
3. Reconcile a separately supplied sample roster with submitted records; differentiate received, unambiguous complete, missing, duplicate and unexpected identifiers.
4. Repeat after a correction without overwritten inputs, with clear scope limitations; use aggregate comparison only, not proof of individual repair.
5. Work offline, with no account, hidden network transfer, telemetry or automatic edits; warn about sensitive counts and positions.
6. Complete the workflow unaided with a fresh fictional fixture and evaluator key before any claim of operator ease or comparative performance.

Current limitations: explicit mapping and explicit disposition vocabulary are required; no live server monitoring or validation of interview authenticity; no inference of full study coverage, skipped questions, anonymization or consent. No native production Kobo export, independent customer adoption, or comparative outcome is asserted. Future work should prioritize genuine user evidence and reproducible comparison before feature breadth.
