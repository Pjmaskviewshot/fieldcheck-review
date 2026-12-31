# FieldCheck Review | 0.3.2
**Offline repeat-integrity review for field research.**

FieldCheck helps research assistants and data stewards inspect a supplied, explicitly mapped export before analysis. It distinguishes direct parent links from chains connected to a unique root, flags relationship and declared-count issues, and generates a privacy-minimized review queue. It does not validate survey answers, certify fieldwork completeness, or edit data.

This is an early MIT-licensed, AI-assisted project, not production-certified or an official Kobo/ODK product. Only fictional examples are supplied. The current package has 70 automated tests passing in Python 3.12 Linux. The maintainer personally reported three successful review reports using the previous 0.3.1 candidate on Windows Python 3.14.4 and provided feedback on professional presentation; this is not independent customer adoption or proof of 0.3.2 Windows support. Cross-platform CI is provided but its results must be checked.

## Try the fictional review
Python 3.10+ is the declared minimum. Extract or clone into a private local folder on a filesystem supporting hard links. Open a terminal in the folder. Use a new output filename.

    python -m fieldcheck_review examples/fictional-odk-shaped.zip --format odk-zip --mapping examples/odk-zip-mapping.json --workflow --output review.md

On Windows, replace python with py -3 if required. Open review.md in a Markdown viewer or text editor. ZIP mode needs no pip installations, account, server, or internet. The default legacy Markdown remains available by omitting --workflow. A private detailed JSON output, including source fingerprint, is available using --detail-json instead of --workflow.

## Optional workbook review
Workbook mode requires a separately installed openpyxl 3.1.5. Use a virtual environment and authorized package source:

    python -m pip install -r requirements.txt
    python -m fieldcheck_review examples/fictional-nested.xlsx --format workbook --mapping examples/workbook-mapping.json --workflow --output workbook-review.md

To install a reviewed local source package in an environment with an appropriate build backend (setuptools>=77):

    python -m pip install --no-index --no-deps --no-build-isolation .
    fieldcheck-review --version

For a normal authorized package-building environment, pip install . or pip install ".[workbook]" installs from the checkout. Package is not claimed published on PyPI. Both console and module commands invoke the same CLI. Example files are in source checkout, not embedded in wheel.

## Review and recheck
Triage separates P1 identifier/direct link concerns from P2 ancestry and declared counts. This is review order, not severity. The report suggests local actions and a human correction/recheck checklist.

    python -m fieldcheck_review evidence/corrected-fictional.zip --format odk-zip --mapping examples/odk-zip-mapping.json --workflow --compare-before examples/fictional-odk-shaped.zip --output recheck.md

Both exports must use the same explicitly supplied mapping. Different counts trigger a possible scope-change warning; even equal counts do not establish matching records. Individual issues are never marked resolved automatically. Comparison is aggregate-only, not stable-ID linkage.

Open [a generated fictional professional report](evidence/preview-professional.md). The standalone visual [HTML preview](evidence/professional-preview.html) renders that report for presentation only; HTML is not a CLI export mode.

## Mapping and interpretation
Select the true root table first in a JSON mapping; specify exact table/member and key/link names and the immediate parent by an earlier zero-based ordinal. Kobo-style sheets commonly use _index and _parent_index, which can change at each export. ODK-like ZIPs may use KEY and PARENT_KEY. Inspect actual source headers; do not assume the schema. Optional expected_count names a declared count on the parent. Never invent it from observed rows or treat zero repeat rows as inherently erroneous.

Direct link means exactly one immediate parent matches. Root-connected means that relation extends through the full ancestor chain to a unique root. Findings are occurrences, not unique persons or incidents. Workbook rows and CSV logical records begin at 2 (header is 1). Locate flagged positions with the private mapping, confirm source corrections with an authorized steward, and regenerate rather than editing reports. Coverage remains unknown.

## Privacy, security and limitations
Trusted authorized exports only. No external network or account required. Markdown omits raw IDs, values, paths and hash but is not anonymous; counts and positions may still be sensitive. Never put actual surveys, credentials or real output into issues. POSIX stage output permissions are restricted; Windows depends on directory ACLs. Hard-link finalization refuses unsafe non-atomic fallback and existing targets; hidden stages may remain after a crash. Do not use arbitrary hostile, encrypted or macro-capable documents. See [privacy](docs/PRIVACY.md) and [security](SECURITY.md). No security certification.

## Evidence and roadmap
Run from source with optional workbook dependency installed:

    python -m unittest discover -s tests -v
    python operator_exercise.py

All 59 previous named regressions remain in the 70-test suite. Two fictional archives produced using actual pinned ODK Central v2026.2.0 CSV/ZIP components passed offline known-answer review; this is not a deployed-server/API qualification. A native Kobo-generated workbook, broader OS/version matrix, independent operator comparisons, and release security reporting still need validation. See [release evidence](docs/RELEASE-GATES.md) and [fixture provenance](THIRD-PARTY-NOTICES.md).

Existing [Kobo worksheet and Power Query workflows](https://support.kobotoolbox.org/merging_dataset_excel_power_query.html) and [ODK Central review](https://docs.getodk.org/central-submissions/) already solve related problems. Our hypothesis is a reusable, narrow local pre-analysis review workflow combining nested ancestry, prioritized human correction actions and aggregate rechecks without rebuilding joins each cycle. We do not claim unique algorithms or demonstrated productivity superiority. See [comparison and validation plan](evidence/MARKET-COMPARISON.md).

## Contribution and license
MIT, copyright 2026 Kerry Kathonde. See [LICENSE](LICENSE), [contributing](CONTRIBUTING.md), [dependency notices](THIRD-PARTY-NOTICES.md). No promise of dedicated support, revenue, or adoption.
