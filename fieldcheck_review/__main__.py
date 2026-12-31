"""Single offline workflow for explicitly mapped workbooks and ODK-shaped ZIPs."""
from __future__ import annotations
import json
import os
import stat
import tempfile
from pathlib import Path
from . import __version__, workbook, odk_zip, report, workflow, value_rules

MAX_MAP = 64 * 1024


def write_new(path: Path, payload: str) -> None:
    """Stage complete bytes privately; publish via a no-overwrite hard link.

    The parent must be a trusted private directory on a filesystem supporting
    hard links. Refuse rather than silently use a non-atomic fallback.
    """
    fd, staged = tempfile.mkstemp(prefix=".fieldcheck-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as out:
            if os.name == "posix" and stat.S_IMODE(os.fstat(out.fileno()).st_mode) & 0o077:
                workbook._fail("private_output_permission")
            out.write(payload)
            out.flush()
            os.fsync(out.fileno())
        # Atomic no-overwrite publication; no source or preexisting target touched.
        os.link(staged, path)
    finally:
        os.unlink(staged)


def main(argv=None):
    parser = workbook.SafeParser(description=__doc__)
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--format", choices=["workbook", "odk-zip"], required=True)
    parser.add_argument("--mapping", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True,
                        help="New report file; choose a private directory.")
    parser.add_argument("--detail-json", action="store_true",
                        help="Write machine-readable receipt including source hash instead of Markdown.")
    parser.add_argument("--workflow", action="store_true", help="Write professional triage and recheck workflow Markdown.")
    parser.add_argument("--compare-before", type=Path, help="Analyze a prior export using the same supplied mapping; workflow Markdown only.")
    parser.add_argument("--rules", type=Path, help="Private version-1 declarative value rule JSON; no expressions.")
    a = parser.parse_args(argv)
    try:
        if a.rules is not None and a.compare_before is not None:
            workbook._fail("incompatible_report_options")
        if a.rules is not None and a.rules.resolve()==a.output.resolve():
            workbook._fail("output_must_be_new")
        if a.detail_json and (a.workflow or a.compare_before is not None):
            workbook._fail("incompatible_report_options")
        if a.compare_before is not None and not a.workflow:
            workbook._fail("incompatible_report_options")
        if a.compare_before is not None and a.compare_before.resolve() == a.output.resolve():
            workbook._fail("output_must_be_new")
        if a.source.resolve() == a.output.resolve() or a.mapping.resolve() == a.output.resolve():
            workbook._fail("output_must_be_new")
        if a.output.exists() or a.output.is_symlink():
            workbook._fail("output_must_be_new")
        with a.mapping.open("rb") as f:
            b = f.read(MAX_MAP + 1)
        if len(b) > MAX_MAP:
            workbook._fail("mapping_too_large")
        try:
            # Reject duplicate JSON object keys, not merely duplicate mapped tables.
            def unique_keys(pairs):
                d = {}
                for k, v in pairs:
                    if k in d:
                        raise ValueError("duplicate mapping key")
                    d[k] = v
                return d
            m = json.loads(b, object_pairs_hook=unique_keys)
        except (ValueError, UnicodeError):
            workbook._fail("invalid_mapping")
        rules=None
        if a.rules is not None:
            with a.rules.open("rb") as f: rb=f.read(MAX_MAP+1)
            if len(rb)>MAX_MAP: workbook._fail("rule_config_too_large")
            try: rules=json.loads(rb,object_pairs_hook=unique_keys)
            except (ValueError,UnicodeError): workbook._fail("invalid_rule_config")
            if rules is None: workbook._fail("invalid_rule_config")
        adapter = workbook if a.format == "workbook" else odk_zip
        receipt = adapter.receipt(a.source, m, rules)
        # Run render validation in both modes before committing any file.
        formatted = report.render(receipt)
        if a.workflow:
            before = adapter.receipt(a.compare_before, m) if a.compare_before is not None else None
            formatted = workflow.render(receipt, before)
        if rules is not None:
            if "value_rules" not in receipt: workbook._fail("invalid_rule_config")
            label="VALUE RULE REVIEW REQUIRED" if receipt["value_rules"]["finding_occurrences"] else "NO FAILED OR UNKNOWN EXPLICIT RULE OUTCOMES"
            formatted = "**Explicit value-rule disposition: "+label+". Relationship findings and scope are separate.**\n\n"+formatted
            formatted += "\n"+value_rules.render(receipt["value_rules"],"Worksheet row" if a.format=="workbook" else "CSV logical record")
        payload = json.dumps(receipt, indent=2) + "\n" if a.detail_json else formatted
        write_new(a.output, payload)
    except workbook.InputError as e:
        # InputError is constructed only from constant adapter error codes.
        parser.exit(2, f"FieldCheck: {e}\n")
    except Exception:
        parser.exit(2, "FieldCheck: input_or_output_failed\n")
    print("FieldCheck: review report written; coverage remains unknown.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
