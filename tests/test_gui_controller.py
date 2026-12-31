"""Independent headless controller and unchanged real-engine integration fixtures."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest

from fieldcheck_review import gui_controller as ctl
from fieldcheck_review import workbook

ROOT=Path(__file__).resolve().parent.parent
FIX=ROOT/"gui-evidence"
RULE=ROOT/"rule-evidence"

def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()

class ControllerTest(unittest.TestCase):
    def session(self,name="original"):
        s=ctl.Session();s.set_source(FIX/(name+".zip"),"odk-zip")
        s.import_mapping(FIX/"repeat-mapping.json");s.set_rules(None)
        return s
    def run_session(self,s):
        s.confirm(True,True);return s.run_review()
    def assert_code(self,code,fn):
        with self.assertRaises(ctl.GuiError) as cm:fn()
        self.assertEqual(cm.exception.code,code)
    def cli_report(self,source,fmt,mapping,rules=None,before=None):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"cli.md"
            cmd=[sys.executable,"-B","-m","fieldcheck_review",str(source),"--format",fmt,
                 "--mapping",str(mapping),"--workflow","--output",str(path)]
            if rules is not None:cmd.extend(["--rules",str(rules)])
            if before is not None:cmd.extend(["--compare-before",str(before)])
            env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1")
            p=subprocess.run(cmd,cwd=ROOT,env=env,check=True,capture_output=True,text=True)
            self.assertIn("coverage remains unknown",p.stdout)
            return path.read_text()
    def test_confirmation_requires_explicit_mapping_and_rule_choice_no_output(self):
        s=ctl.Session();s.set_source(FIX/"original.zip","odk-zip")
        self.assert_code("explicit_confirmation_required",lambda:s.confirm(False,True))
        self.assert_code("configuration_incomplete",lambda:s.confirm(True,True))
        s.import_mapping(FIX/"repeat-mapping.json")
        self.assert_code("configuration_incomplete",lambda:s.confirm(True,True))
        s.set_rules(None)
        self.assert_code("explicit_confirmation_required",lambda:s.confirm(True,False))
        self.assert_code("explicit_confirmation_required",s.run_review)
        with tempfile.TemporaryDirectory() as td:
            output=Path(td)/"review.md"
            self.assert_code("review_required",lambda:s.save_report(output))
            self.assertFalse(output.exists())
    def test_fresh_nested_fixture_real_engine_results_and_cli_parity(self):
        s=self.session();original=digest(FIX/"original.zip")
        r=self.run_session(s)
        self.assertEqual((r.root_rows,r.repeat_rows,r.p1,r.p2),(12,28,12,8))
        self.assertEqual((r.relationships[1].directly_linked,r.relationships[1].connected),(10,6))
        self.assertEqual(len(r.filtered(priority=2)),8)
        self.assertEqual(len(r.filtered(priority=2,table=2)),4)
        self.assertIn("UNKNOWN",r.aggregate)
        self.assertEqual(r.full_report,self.cli_report(FIX/"original.zip","odk-zip",FIX/"repeat-mapping.json"))
        self.assertEqual(original,digest(FIX/"original.zip"))
        for forbidden in ("PRIVATE-FICTION-","survey.csv","survey-visits",original,str(FIX)):
            self.assertNotIn(forbidden,r.full_report)
            self.assertNotIn(forbidden,r.aggregate)
        self.assertNotIn("CSV logical record",r.aggregate)
    def test_native_header_helper_is_literal_private_and_no_inference(self):
        self.assertTrue(ctl.schema_available())
        h=ctl.inspect_local_schema(FIX/"original.zip","odk-zip")
        self.assertEqual(h["schema"],"fieldcheck-local-schema/1")
        self.assertTrue(h["relationship_confirmation_required"])
        self.assertEqual(len(h["tables"]),3)
        self.assertIn("declared_visits",h["tables"][0]["columns"])
        self.assertIn("KEY",h["tables"][0]["key_candidates"])
        self.assertNotIn("PRIVATE-FICTION-",json.dumps(h))
        self.assertTrue(all("parent" not in t and "expected_count" not in t for t in h["tables"]))
    def test_no_code_rule_construction_uses_real_rule_admission(self):
        s=ctl.Session();s.set_source(RULE/"fictional-audit.zip","odk-zip");s.import_mapping(RULE/"mapping.json")
        rows=[
            ctl.make_rule(0,"PRIVATE_QUANTITY","required",when_column="PRIVATE_STATUS",when_equals="ACTIVE"),
            ctl.make_rule(0,"PRIVATE_CATEGORY","allowed",allowed_values=["BLUE","YELLOW"]),
            ctl.make_rule(0,"PRIVATE_QUANTITY","numeric_range",minimum="0",maximum="100",when_column="PRIVATE_STATUS",when_equals="ACTIVE"),
            ctl.make_rule(0,"PRIVATE_CODE","unique"),
            ctl.make_rule(1,"PRIVATE_MINUTES","numeric_range",minimum="0",maximum="60")]
        s.set_rules({"version":1,"rules":rows});r=self.run_session(s)
        self.assertTrue(r.rules_applied)
        self.assertEqual(len(r.rule_counts),5)
        self.assertGreater(r.rule_occurrences,0)
        self.assertTrue(any(x.unknown for x in r.rule_counts))
        self.assertEqual(r.full_report,self.cli_report(RULE/"fictional-audit.zip","odk-zip",RULE/"mapping.json",RULE/"rules.json"))
        for forbidden in ("PRIVATE_QUANTITY","PRIVATE_STATUS","PRIVATE_CODE","BLUE","YELLOW","ACTIVE","fictional-site.csv",str(RULE),digest(RULE/"fictional-audit.zip")):
            self.assertNotIn(forbidden,r.full_report)
            self.assertNotIn(forbidden,r.aggregate)
        self.assertIn("Unknown is not pass",r.aggregate)
        self.assert_code("invalid_rule_config",lambda:ctl.make_rule(0,"x","numeric_range",minimum="100",maximum="1"))
    def test_rule_file_incompatible_with_prior_explicit_hold(self):
        s=ctl.Session();s.set_source(RULE/"fictional-audit.zip","odk-zip")
        s.import_mapping(RULE/"mapping.json");s.import_rules(RULE/"rules.json");s.set_prior(RULE/"fictional-audit.zip")
        self.assert_code("incompatible_report_options",lambda:s.confirm(True,True))
        self.assertIsNone(s.result)
    def test_recheck_actual_engine_three_dispositions(self):
        for name,verdict in [("revised","SCOPE UNCONFIRMED"),("changed","SCOPE CHANGE POSSIBLE"),("original","IDENTICAL INPUT BYTES")]:
            s=self.session(name);s.set_prior(FIX/"original.zip")
            r=self.run_session(s)
            self.assertIn(verdict,r.comparison_disposition)
            self.assertIn("Aggregate only; no individual corrections verified.",r.aggregate)
            self.assertEqual(r.full_report,self.cli_report(FIX/(name+".zip"),"odk-zip",FIX/"repeat-mapping.json",before=FIX/"original.zip"))
        self.assertEqual((r.p1,r.p2),(12,8))
    def test_missing_or_wrong_mapping_refuses_no_report_and_constant_error(self):
        s=self.session();m=json.loads((FIX/"repeat-mapping.json").read_text())
        m["tables"][1]["link"]="PRIVATE-NONEXISTENT-HEADER";s.set_mapping(m)
        self.assertFalse(s.rules_chosen)
        s.set_rules(None);s.confirm(True,True)
        with self.assertRaises(ctl.GuiError) as cm:s.run_review()
        self.assertNotIn("PRIVATE-NONEXISTENT-HEADER",str(cm.exception))
        self.assertEqual(cm.exception.code,"mapped_column_missing_or_duplicate")
        self.assertIsNone(s.result)
    def test_duplicate_json_keys_and_malformed_config_are_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"p.json";p.write_text('{"tables":[],"tables":[]}')
            self.assert_code("invalid_mapping",lambda:ctl.load_config(p,"mapping"))
            p.write_text('{"version":1,"rules":[],"rules":[]}')
            self.assert_code("invalid_rule_config",lambda:ctl.load_config(p,"rule"))
    def test_confirmed_source_bytes_change_invalidates_result_and_confirmation(self):
        with tempfile.TemporaryDirectory() as td:
            source=Path(td)/"copy.zip";shutil.copyfile(FIX/"original.zip",source)
            s=self.session();s.set_source(source,"odk-zip");s.confirm(True,True)
            with source.open("ab") as f:f.write(b"synthetic change")
            self.assert_code("confirmed_source_changed",s.run_review)
            self.assertFalse(s.confirmed);self.assertIsNone(s.result)
    def test_mapping_change_invalidates_configuration_and_rules(self):
        s=ctl.Session();s.set_source(RULE/"fictional-audit.zip","odk-zip")
        s.import_mapping(RULE/"mapping.json");s.import_rules(RULE/"rules.json");self.run_session(s)
        m=json.loads((RULE/"mapping.json").read_text());m["tables"].pop()
        s.set_mapping(m)
        self.assertFalse(s.confirmed);self.assertFalse(s.rules_chosen);self.assertIsNone(s.result)
        self.assert_code("explicit_confirmation_required",s.run_review)
    def test_safe_new_output_no_clobber_permissions_and_aggregate_privacy(self):
        s=self.session();r=self.run_session(s)
        with tempfile.TemporaryDirectory() as td:
            t=Path(td);full=t/"full.md";agg=t/"agg.txt"
            s.save_report(full);s.save_report(agg,aggregate=True)
            self.assertEqual(full.read_text(),r.full_report)
            self.assertEqual(agg.read_text(),r.aggregate)
            if os.name=="posix":
                self.assertEqual(stat.S_IMODE(full.stat().st_mode)&0o077,0)
                self.assertEqual(stat.S_IMODE(agg.stat().st_mode)&0o077,0)
            self.assert_code("output_must_be_new",lambda:s.save_report(full))
            self.assert_code("output_must_be_new",lambda:s.save_report(FIX/"repeat-mapping.json"))
            self.assert_code("report_extension_required",lambda:s.save_report(t/"unsafe.zip"))
            old=full.read_bytes()
            if os.name=="posix":
                link=t/"link.md";link.symlink_to(full)
                self.assert_code("output_must_be_new",lambda:s.save_report(link))
                self.assertEqual(full.read_bytes(),old)
            self.assertFalse(any(t.glob(".fieldcheck-*.tmp")))
    def test_workbook_controller_real_adapter_cli_parity(self):
        import importlib.util
        if importlib.util.find_spec("openpyxl") is None:self.skipTest("optional workbook dependency unavailable")
        s=ctl.Session();source=ROOT/"examples"/"fictional-nested.xlsx";mapping=ROOT/"examples"/"workbook-mapping.json"
        s.set_source(source,"workbook");s.import_mapping(mapping);s.set_rules(None);r=self.run_session(s)
        self.assertEqual(r.unit,"worksheet row")
        self.assertEqual(r.full_report,self.cli_report(source,"workbook",mapping))
        h=ctl.inspect_local_schema(source,"workbook")
        self.assertTrue(h["relationship_confirmation_required"])
    def test_no_native_display_reports_constant_hold_without_running_engine(self):
        if os.name!="posix" or os.environ.get("DISPLAY"):self.skipTest("native display may exist")
        env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1")
        env.pop("DISPLAY",None);env.pop("WAYLAND_DISPLAY",None)
        p=subprocess.run([sys.executable,"-B","-m","fieldcheck_review.gui"],cwd=ROOT,env=env,capture_output=True,text=True,timeout=10)
        self.assertEqual(p.returncode,2)
        self.assertEqual(p.stdout.strip(),"FieldCheck: native_gui_unavailable")
        self.assertEqual(p.stderr,"")
