"""Independent release hardening checks; all fixtures are wholly fictional."""
import io
import os
import stat
import subprocess
import sys
import tempfile
import unittest
import warnings
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile, ZIP_DEFLATED

from fieldcheck_review import _xlsx_limits as limits, workbook, odk_zip
from fieldcheck_review.__main__ import write_new

ROOT = Path(__file__).resolve().parents[1]


def container(extra=(), contents=b"<Types/>", workbook_xml=b"<workbook/>"):
    out = io.BytesIO()
    with ZipFile(out, "w", ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", contents)
        z.writestr("xl/workbook.xml", workbook_xml)
        for name, data in extra:
            z.writestr(name, data)
    return out.getvalue()


class ReleaseSafety(unittest.TestCase):
    def test_output_private_and_no_leftover_stage(self):
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / "report.md"
            write_new(target, "fictional output")
            self.assertEqual(target.read_text(encoding="utf-8"), "fictional output")
            if os.name == "posix":
                self.assertEqual(stat.S_IMODE(target.stat().st_mode) & 0o077, 0)
            self.assertEqual(list(Path(d).iterdir()), [target])

    def test_existing_output_never_overwritten_and_stage_removed(self):
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / "report.md"
            target.write_text("unchanged")
            with self.assertRaises(FileExistsError):
                write_new(target, "replacement")
            self.assertEqual(target.read_text(encoding="utf-8"), "unchanged")
            self.assertEqual(list(Path(d).iterdir()), [target])

    def test_staging_failure_does_not_publish_partial_file(self):
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / "report.md"
            with patch("fieldcheck_review.__main__.os.fsync", side_effect=OSError):
                with self.assertRaises(OSError):
                    write_new(target, "do not publish")
            self.assertFalse(target.exists())
            self.assertEqual(list(Path(d).iterdir()), [])

    def test_link_failure_never_uses_nonatomic_fallback(self):
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / "report.md"
            with patch("fieldcheck_review.__main__.os.link", side_effect=OSError):
                with self.assertRaises(OSError):
                    write_new(target, "do not publish")
            self.assertFalse(target.exists())
            self.assertEqual(list(Path(d).iterdir()), [])

    def test_direct_internal_commands_refuse_without_leaking_argument(self):
        for name in ("workbook", "odk_zip", "report"):
            with self.subTest(module=name), tempfile.TemporaryDirectory() as d:
                target = Path(d) / "FICTIONAL-SECRET-not-person.json"
                result = subprocess.run([sys.executable, "-m", f"fieldcheck_review.{name}",
                    "FICTIONAL-SECRET-not-person", "--output", str(target)], cwd=ROOT,
                    text=True, capture_output=True, timeout=10)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("use python -m fieldcheck_review", result.stderr)
                self.assertNotIn("FICTIONAL-SECRET", result.stdout + result.stderr)
                self.assertFalse(target.exists())

    def test_container_member_limit_and_aggregate_bytes(self):
        # Use small mocked policy limits; never generate a real decompression bomb.
        raw = container([("xl/a.xml", b"x" * 48), ("xl/b.xml", b"x" * 48)])
        with patch.object(limits, "MAX_CONTAINER_MEMBERS", 3):
            with self.assertRaisesRegex(limits.WorkbookContainerError, "workbook_container_limit"):
                limits.verify_container(raw)
        with patch.object(limits, "MAX_MEMBER_BYTES", 32):
            with self.assertRaisesRegex(limits.WorkbookContainerError, "workbook_container_limit"):
                limits.verify_container(raw)
        with patch.object(limits, "MAX_EXPANDED_BYTES", 100):
            with self.assertRaisesRegex(limits.WorkbookContainerError, "workbook_container_limit"):
                limits.verify_container(raw)

    def test_container_refuses_unsafe_member_and_case_duplicate(self):
        for entries in [[("../outside.xml", b"x")], [("XL/workbook.xml", b"x")]]:
            with self.subTest(entries=entries), self.assertRaisesRegex(
                    limits.WorkbookContainerError, "workbook_container_member"):
                limits.verify_container(container(entries))
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            raw = container([("xl/workbook.xml", b"x")])
        with self.assertRaisesRegex(limits.WorkbookContainerError, "workbook_container_member"):
            limits.verify_container(raw)

    def test_container_macro_and_xml_policy(self):
        with self.assertRaisesRegex(limits.WorkbookContainerError, "workbook_unsupported_package"):
            limits.verify_container(container([("xl/vbaProject.bin", b"fictional")]))
        with self.assertRaisesRegex(limits.WorkbookContainerError, "workbook_unsupported_package"):
            limits.verify_container(container(contents=b"<Types>macroEnabled</Types>"))
        for raw in (b"<!DOCTYPE workbook [<!ENTITY x 'fictional'>]><workbook/>",
                    "<workbook/>".encode("utf-16")):
            with self.assertRaisesRegex(limits.WorkbookContainerError, "workbook_unsupported_xml"):
                limits.verify_container(container(workbook_xml=raw))

    def test_actual_workbook_preflight_and_aggregate_bounds(self):
        import json
        source = ROOT / "examples" / "fictional-nested.xlsx"
        mapping = json.loads((ROOT / "examples" / "workbook-mapping.json").read_text(encoding="utf-8"))
        with patch.object(workbook, "MAX_TOTAL_RECORDS", 5):
            with self.assertRaisesRegex(workbook.InputError, "aggregate_table_limit"):
                workbook.receipt(source, mapping)
        with patch.object(workbook, "MAX_TOTAL_CELLS", 5):
            with self.assertRaisesRegex(workbook.InputError, "aggregate_table_limit"):
                workbook.receipt(source, mapping)
        with patch.object(limits, "MAX_MEMBER_BYTES", 8):
            with self.assertRaisesRegex(workbook.InputError, "workbook_container_limit"):
                workbook.receipt(source, mapping)

    def test_zip_aggregate_bounds(self):
        import json
        source = ROOT / "examples" / "fictional-odk-shaped.zip"
        mapping = json.loads((ROOT / "examples" / "odk-zip-mapping.json").read_text(encoding="utf-8"))
        with patch.object(odk_zip, "MAX_TOTAL_RECORDS", 2):
            with self.assertRaisesRegex(workbook.InputError, "aggregate_table_limit"):
                odk_zip.receipt(source, mapping)
        with patch.object(odk_zip, "MAX_TOTAL_CELLS", 2):
            with self.assertRaisesRegex(workbook.InputError, "aggregate_table_limit"):
                odk_zip.receipt(source, mapping)

    def test_trusted_xlsx_suffix_gate(self):
        import json
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "fictional.xlsm"
            p.write_bytes((ROOT / "examples" / "fictional-nested.xlsx").read_bytes())
            mapping = json.loads((ROOT / "examples" / "workbook-mapping.json").read_text(encoding="utf-8"))
            with self.assertRaisesRegex(workbook.InputError, "workbook_unsupported_package"):
                workbook.receipt(p, mapping)


if __name__ == "__main__":
    unittest.main()
