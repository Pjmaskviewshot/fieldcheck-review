# FieldCheck Review
**An offline, no-code-first data-quality review workflow for field research.**

FieldCheck helps a researcher or authorized data steward review a trusted export before analysis: inspect table headers, explicitly map repeat relationships, check locally configured value rules, prioritize findings, reconcile submitted records against an optional sample roster, and review aggregate rechecks without disclosing record identifiers. It is a local desktop and command-line utility, not an AI service, survey collection platform, or certification of actual fieldwork. No network or account is needed for review.

MIT | Current version: see [project metadata](pyproject.toml) | Active development | Examples use fictional data. No Kobo or ODK endorsement, verified adoption or productivity claim.

## Start the desktop review
Python 3.10+ with Tkinter/Tk and a desktop display is required. ZIP review has no third-party Python dependency. XLSX requires the separately installed openpyxl 3.1.5. From the extracted source folder:

    python -m fieldcheck_review.gui

Windows: replace python with py -3 if needed. If Tk is unavailable, use the command-line review or your OS-provided Python/Tk distribution; this package does not install a desktop runtime. Choose the supplied fictional ZIP or XLSX to learn the process. Choose a private local folder with hard-link support, not a network share or unsupported removable drive. No automatic file uploads or edits.

1. Choose an authorized file and explicit format. Inspect header names locally.
2. Confirm the root table, key/link columns and immediate parent for each repeat; supply declared child counts only if collected explicitly.
3. Choose no rules deliberately, or define private required, allowed, inclusive numeric range or uniqueness checks with optional same-row equality condition.
4. Confirm mapping and rules, run review, inspect priorities and filtered findings. Unknown coverage and ambiguous applicability are not pass.
5. Choose a new private output file. The full report carries ordinal positions but not raw record identifiers or values; an aggregate preview omits positions. Counts can still be sensitive. Never share actual reports without authorization.

The optional previous-export comparison is relationship-only: rule audit and prior comparison cannot be combined yet. It compares aggregate results under the same supplied mapping; neither matching counts nor reduced findings proves identical scope or individual corrections.

## Command-line quick start
From the source folder:

    python -m fieldcheck_review examples/fictional-odk-shaped.zip --format odk-zip --mapping examples/odk-zip-mapping.json --workflow --output review.md

Optional workbook review (requires authorized installation of listed dependency):
    
    python -m pip install -r requirements.txt
    python -m fieldcheck_review examples/fictional-nested.xlsx --format workbook --mapping examples/workbook-mapping.json --workflow --output workbook-review.md

Use the separate schema inspector for **private** table/header discovery:

    python -m fieldcheck_review.schema evidence/all-input.zip --format odk-zip --output headers-private.json

Headers and filenames can be sensitive; schema output is private, not a shareable report. Candidate column-name hints are not automatic mapping, parent inference or evidence of valid keys.

Example explicit rules:

    python -m fieldcheck_review rule-evidence/fictional-audit.zip --format odk-zip --mapping rule-evidence/mapping.json --workflow --rules rule-evidence/rules.json --output value-review.md

Relationship-only aggregate recheck:

    python -m fieldcheck_review evidence/corrected-fictional.zip --format odk-zip --mapping examples/odk-zip-mapping.json --workflow --compare-before examples/fictional-odk-shaped.zip --output recheck.md

Default legacy Markdown remains available without --workflow. Private --detail-json adds source fingerprint and positions; do not publish it. Check the [rule guide](docs/VALUE-RULES.md), [schema guide](docs/SCHEMA-ASSISTANT.md), [desktop workflow](docs/DESKTOP-GUI-CANDIDATE.md) and [privacy limits](docs/PRIVACY.md).

## Optional sample-roster reconciliation (desktop and command line)
Open the **Optional roster** tab. Choose a local flat submissions CSV and optionally a separately supplied expected-sample CSV. Select the exact identifier and disposition columns; confirm that the disposition vocabulary matches your data. Run the review, inspect flagged logical CSV positions, and save a new private detailed JSON or the restricted generic summary. With no roster the supplied-roster receipt remains unknown. Overall study coverage is always unknown. The workflow does not infer native Kobo/ODK roster semantics or certify interviews.

Try the two fictional CSV files in `roster-evidence/` to learn the workflow without private survey data. The equivalent command is:

    python -m fieldcheck_review.roster_cli roster-evidence/fictional-submissions.csv --id-column sample_id --disposition-column status --roster roster-evidence/fictional-roster.csv --roster-id-column expected_id --output roster-review.json

Default summary deliberately omits detailed counts and identities; private detail requires explicit --detail-json. The denominator and dispositions are explicitly provided, not inferred, and cannot certify participant consent, completion or actual fieldwork. [See roster guide](docs/ROSTER-REVIEW.md).

## Installation and project status
Run from source without package installation for ZIP/Tk. If using a reviewed local build environment with setuptools>=77, install offline:

    python -m pip install --no-index --no-deps --no-build-isolation .
    fieldcheck-review --version

The package exposes fieldcheck-review, fieldcheck-schema, fieldcheck-roster and fieldcheck-desktop entry points. For authorized connected installation with workbook support, pip install ".[workbook]" from checkout. Python/Tk and dependencies are installed separately; no PyPI publication claim. Sample files remain in source checkout, not application wheel.

## What the report means
Kobo-style _index/_parent_index and ODK-shaped KEY/PARENT_KEY are hints only. Direct link means exactly one immediate mapped parent; root-connected means its chain extends to a unique root. Findings count occurrences, not unique people. A parent with no repeat rows can be legitimate; optional declared count is only a supplied value. Rules explicitly distinguish pass, fail, unknown and not applicable; conditions do not implement XLSForm relevance or cross-field survey logic. Workbook header row 1 and CSV logical record 1 are headers; use local mapping for positions. Confirm scope and source corrections with an authorized steward. No automated deletions or edits.

## Verified evidence and limitations
For the current release, the local suite collected 127 tests: 126 passed and one native Windows/macOS test was skipped on Linux. The actual native Windows roster workflow passed using fictional input files. The latest hosted matrix is visible in [GitHub Actions](https://github.com/Pjmaskviewshot/fieldcheck-review/actions); a queued or in-progress check is not evidence of a pass. [Release qualification](docs/RELEASE-GATES.md) records scope and outstanding work.

For the current release, the integrated pre-release snapshot (version label 0.4.1 before final version bump) passed the actual Windows Python 3.14.4/Tk native roster smoke: local fixture selection, review, both save modes and no-roster unknown; the desktop window opened and closed. Dialog answers were injected in the smoke harness. The release has 127 collected local tests (126 pass, one platform-specific skip); this is not unaided usability or native macOS evidence for the new feature. [Practical benchmark](docs/FIELD-QUALITY-BENCHMARK.md).

### Earlier release evidence
For 0.4.0, 118 automated tests passed on cloud Linux/Python 3.12: 70 previous-release checks, 11 rule checks, 12 schema checks, 13 GUI/controller checks, 12 standalone roster checks. Previous 0.3.2 functionality remains intact. Exact pre-release GUI/controller source also completed six scripted native Windows workflow checks on Python 3.14.4/Tk8.6.15, with an actual mapped Tk window and 142 widgets: header inspection, explicit mapping/rules, review/filtering, save/no-overwrite/privacy and same-count recheck. Synthetic file/confirmation dialog responses were injected; this is not independent usability, screenshot or accessibility testing. The maintainer personally reported three successful reports on Windows Python 3.14.4 using the earlier 0.3.1 prototype and gave presentation feedback. Neither establishes customer adoption. The initial roster CLI was Linux-tested at that release.

For 0.4.1, the corrected portability suite recorded 119 passing tests and one native Windows/macOS smoke test skipped on Linux. Windows test reads now use explicit UTF-8; platform line endings are accounted for; a deterministic failure test and a native desktop smoke test replace the incorrect assumption that macOS is headless. Hosted matrix results for this revision must be checked separately.

Two fictional nested ZIPs generated with pinned actual ODK Central v2026.2.0 exporter components were independently verified. Not a deployed Central server/API or native Kobo workbook qualification. The bundled workbook is a structural fictional example. CI is configured for Python 3.10–3.14 on standard hosted Linux/Windows/macOS runners and skips private repositories; only observed runs support platform claims.

Existing [Kobo repeat worksheets and Power Query guidance](https://support.kobotoolbox.org/merging_dataset_excel_power_query.html) and [ODK Central review](https://docs.getodk.org/central-submissions/) address related workflows. FieldCheck's hypothesis is a reusable explicit mapping, local triage and privacy-conscious recheck without repeated custom joins. No measured superiority, demand or revenue claim. Independent operator trials, native exports, broader CI and accessibility remain meaningful next steps.

Trusted ordinary authorized inputs only. No hostile-file sandbox, anonymity/completeness guarantees or security certification. Output uses no-overwrite hard-link staging; Windows relies on directory ACL. Crash can leave stage files. Keep configuration, inputs and receipts private. See [security](SECURITY.md), [release gates](docs/RELEASE-GATES.md), and [provenance](THIRD-PARTY-NOTICES.md).

## Reproduce and contribute
With optional workbook dependency available, run:

    python -m unittest discover -s tests -v
    python operator_exercise.py

See [CONTRIBUTING](CONTRIBUTING.md). FieldCheck Review is licensed under MIT; copyright 2026 Kerry Kathonde. See [LICENSE](LICENSE) and [security policy](SECURITY.md). No guaranteed support SLA.
