import copy,json,unittest
from pathlib import Path
from fieldcheck_review.report import render
BASE=Path(__file__).resolve().parent.parent
def fixture(path):
    return json.loads((BASE/path).read_text(encoding="utf-8"))
class Tests(unittest.TestCase):
    def setUp(self): self.r=fixture('examples/odk-zip-receipt.json')
    def test_zip_summary(self):
        s=render(self.r)
        self.assertIn('| 1 → 2 | 1/2 | 2 | 0',s)
        self.assertIn('| 1 | 3 | Parent absent',s)
        self.assertIn('not a certification',s)
    def test_xlsx_summary(self):
        s=render(fixture('examples/workbook-receipt.json'))
        self.assertIn('| 1 → 2 | 3/5 | 4 | 1',s)
        self.assertIn('3 matched; 0 mismatched; 1 not evaluable.',s)
        self.assertIn('worksheet row',s.lower())
    def test_no_private_fields(self):
        self.r['input_sha256']='CANARY'; self.r['limits']='CANARY'; self.r['position_convention']='CANARY'; self.r['findings'][0]['source']='CANARY'
        self.assertNotIn('CANARY',render(self.r))
    def test_no_clear_false_pass(self):
        self.r['findings']=[]
        self.assertIn('not a full-data pass',render(self.r))
    def test_inconsistent_counts(self):
        self.r['edges'][0]['direct_link_counts']['linked']=5
        with self.assertRaises(ValueError): render(self.r)
    def test_inconsistent_ancestry(self):
        self.r['edges'][1]['linked_and_root_connected']=2
        with self.assertRaises(ValueError): render(self.r)
    def test_malformed_kind(self):
        self.r['findings'][0]['kind']='CANARY'
        with self.assertRaises(ValueError): render(self.r)
    def test_unknown_schema(self):
        self.r['schema']='unknown'
        with self.assertRaises(ValueError): render(self.r)
    def test_count_rule_bad_total(self):
        r=fixture('examples/workbook-receipt.json'); r['edges'][0]['count_rule']['matched']=99
        with self.assertRaises(ValueError): render(r)
    def test_count_finding_edge_specific(self):
        r=fixture('examples/workbook-receipt.json')
        for f in r['findings']:
            if f['kind']=='count_rule_not_evaluable': f['child_table']=2
        self.assertIn('Declared count cannot be evaluated (repeat table 2)',render(r))
    def test_root_only(self):
        self.r['tables']=self.r['tables'][:1]; self.r['edges']=[]; self.r['findings']=[]
        self.assertIn('repeat coverage remains unknown',render(self.r))
if __name__=='__main__': unittest.main()
