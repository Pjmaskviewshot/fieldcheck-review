# Private schema inspection (0.4 experimental release)
A local header-discovery tool helps a reviewer select mapped tables and columns before analyzing an authorized trusted export. API:

    from fieldcheck_review.schema import inspect_schema
    result = inspect_schema("my-private-export.zip", "odk-zip")

Or write a new private JSON file, no external dependencies for ZIP:

    python -m fieldcheck_review.schema evidence/all-input.zip --format odk-zip --output my-private-headers.json

For workbook format use --format workbook with openpyxl separately installed. Unlike normal review receipts, this output DOES expose local table/member names and column labels, which may contain sensitive names. Do not upload/share schema JSON without checking. No source path, raw record values, source hash, or inferred dataset counts are returned. Headers are reported exactly in original order, no trimming/case mapping. Known-name hints match KEY/PARENT_KEY or _index/_parent_index exactly; they only suggest candidate columns, never parent table, key validity, declared repeat count, table selection or root, and cannot confirm a relationship. Require explicit user confirmation of parent paths, mapping and optional expected counts. Normal adapter verifies selected mapping and reads rows later; this is explicitly not a general file validation certificate or coverage analysis.

Header-only logical discovery: ZIP reads first logical CSV record only (bounded decoded line iterator may buffer extra bytes, does not traverse body records or certify CRC/body validity beyond parsed header); no extraction. Workbook uses existing bounded OOXML container preflight over compressed payload before reading first worksheet row. Library may parse ancillary shared strings/internal metadata during load. No data row values are exposed. All discovered CSVs or worksheets are included, up to 32. Non-CSV archive members ignored. If ordinary headers are missing, duplicate, non-string, formula/error, blank gaps, too large or contain Unicode control characters, refuse inspection and ask reviewer to inspect/fix the authorized copy (no automatic file edit). Trailing empty worksheets may be rejected rather than guessed. Header labels max 1024 characters; header max 64Ki characters; all combined 256Ki characters; column, archive and member limits retained. Ordinary authorized trusted files only; no hostile-input guarantee. Workbook max row/dimension metadata limits and actual header dimensions enforced. Names rendered as JSON strings; UI consumers must use literal safe text rendering, never raw HTML/script. Use a private directory and filesystem hard-link support for output; existing output is refused. Error codes constant and no raw filename/path on stdout/stderr.

API result root: schema=fieldcheck-local-schema/1, format, tables, relationship_confirmation_required=true, scope. Each table has ordinal, name, columns, key_candidates, link_candidates only. Errors raise workbook.InputError with constant codes. The result deliberately is not a valid review mapping; UI requires explicit root/parent choices.

Fictional component-produced ZIP and original fictional workbook inspected successfully; 12 new tests pass along with 81 existing tests. No user/production records, no public action.
