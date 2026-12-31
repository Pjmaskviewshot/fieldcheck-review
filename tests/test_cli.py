"""End-to-end checks using the package as a real command in a clean copy."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class TestCLI(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d = Path(self.tmp.name)
        self.pkg = self.d / "package with spaces"
        self.pkg.mkdir()
        shutil.copytree(ROOT / "fieldcheck_review", self.pkg / "fieldcheck_review",
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        shutil.copytree(ROOT / "examples", self.pkg / "examples")

    def invoke(self, *args, no_site=False):
        return subprocess.run([sys.executable, *(["-S"] if no_site else []),
                               "-m", "fieldcheck_review", *map(str,args)],
                              cwd=self.pkg, text=True, capture_output=True, timeout=20)
    def paths(self, fmt):
        if fmt == "workbook":
            return self.pkg / "examples/fictional-nested.xlsx", self.pkg / "examples/workbook-mapping.json"
        return self.pkg / "examples/fictional-odk-shaped.zip", self.pkg / "examples/odk-zip-mapping.json"

    def run_review(self, fmt, *extra, source=None, mapping=None, target=None, no_site=False):
        s, m = self.paths(fmt)
        result=self.invoke(source or s, "--format",fmt,"--mapping",mapping or m,
                           "--output",target or self.d / "review.md", *extra, no_site=no_site)
        return result

    def test_workbook_one_command(self):
        s,m=self.paths("workbook")
        before=[x.read_bytes() for x in (s,m)]
        r=self.run_review("workbook")
        self.assertEqual(r.returncode,0,r.stderr)
        report=(self.d/"review.md").read_text(encoding="utf-8")
        self.assertEqual(report,(ROOT/"examples/workbook-review.md").read_text(encoding="utf-8"))
        self.assertIn("3/5 | 4 | 1",report)
        self.assertIn("coverage",report)
        self.assertNotIn("private label",report)
        self.assertNotIn(str(s),r.stdout+report)
        self.assertEqual(before,[x.read_bytes() for x in (s,m)])

    def test_zip_offline_standard_library_only(self):
        r=self.run_review("odk-zip",no_site=True)
        self.assertEqual(r.returncode,0,r.stderr)
        self.assertEqual((self.d/"review.md").read_text(encoding="utf-8"),(ROOT/"examples/odk-zip-review.md").read_text(encoding="utf-8"))

    def test_detail_json_matches_input_hash_and_expected_counts(self):
        s,_=self.paths("odk-zip")
        p=self.d/"receipt.json"
        r=self.run_review("odk-zip","--detail-json",target=p)
        self.assertEqual(r.returncode,0,r.stderr)
        j=json.loads(p.read_text(encoding="utf-8"))
        self.assertEqual(j["input_sha256"],hashlib.sha256(s.read_bytes()).hexdigest())
        self.assertEqual(j["edges"][1]["linked_and_root_connected"],1)
        self.assertEqual(j["edges"][1]["direct_link_counts"]["linked"],2)

    def test_existing_output_is_untouched(self):
        p=self.d/"review.md"
        p.write_text("keep")
        r=self.run_review("workbook",target=p)
        self.assertEqual(r.returncode,2)
        self.assertEqual(p.read_text(encoding="utf-8"),"keep")

    def test_cannot_overwrite_inputs(self):
        s,m=self.paths("workbook")
        for p in (s,m):
            before=p.read_bytes()
            r=self.run_review("workbook",target=p)
            self.assertEqual(r.returncode,2)
            self.assertEqual(p.read_bytes(),before)

    def test_duplicate_json_keys_rejected(self):
        p=self.d/"private-canary-mapping.json"
        p.write_text('{"tables":[],"tables":[]}')
        r=self.run_review("workbook",mapping=p)
        self.assertEqual(r.returncode,2)
        self.assertEqual(r.stderr,"FieldCheck: invalid_mapping\n")
        self.assertFalse((self.d/"review.md").exists())

    def test_absent_input_and_invalid_arg_do_not_leak(self):
        p=self.d/"MISSING-CANARY.xlsx"
        r=self.run_review("workbook",source=p)
        self.assertEqual(r.returncode,2)
        self.assertNotIn("CANARY",r.stdout+r.stderr)
        self.assertFalse((self.d/"review.md").exists())
        a=self.invoke("--MISSING-CANARY")
        self.assertEqual(a.returncode,2)
        self.assertNotIn("CANARY",a.stdout+a.stderr)

    def test_format_mismatch(self):
        s,_=self.paths("workbook")
        r=self.run_review("odk-zip",source=s)
        self.assertEqual(r.returncode,2)
        self.assertFalse((self.d/"review.md").exists())

    def test_existing_symlink_refused(self):
        target=self.d/"never-overwrite.txt"
        target.write_text("keep")
        link=self.d/"review.md"
        try: link.symlink_to(target)
        except OSError: self.skipTest("platform cannot create symlink")
        r=self.run_review("odk-zip",target=link)
        self.assertEqual(r.returncode,2)
        self.assertEqual(target.read_text(encoding="utf-8"),"keep")
        self.assertTrue(link.is_symlink())

    def test_no_raw_source_or_mapping_in_report(self):
        s,m=self.paths("odk-zip")
        r=self.run_review("odk-zip")
        self.assertEqual(r.returncode,0,r.stderr)
        out=(self.d/"review.md").read_text(encoding="utf-8")
        for token in ["survey-roster.csv","PARENT_KEY",hashlib.sha256(s.read_bytes()).hexdigest(),str(m),str(s)]:
            self.assertNotIn(token,out)


if __name__ == "__main__":
    unittest.main()
