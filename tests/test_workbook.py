import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from openpyxl import Workbook
from fieldcheck_review.workbook import receipt, InputError

SECRET='FICTIONAL-CANARY-not-a-person'
SHEETS=['households private label','members private label','visits private label']
MAP={'tables':[{'sheet':SHEETS[0],'key':'_index'},
               {'sheet':SHEETS[1],'key':'_index','parent':0,'link':'_parent_index','expected_count':'declared'},
               {'sheet':SHEETS[2],'key':'_index','parent':1,'link':'_parent_index','expected_count':'visits'}]}

def build(path,variant='default'):
    w=Workbook(); h=w.active; h.title=SHEETS[0]
    h.append(['_index','declared','notes'])
    for row in [(1,2,SECRET),(2,1,SECRET),(3,0,SECRET)]:h.append(row)
    m=w.create_sheet(SHEETS[1]);m.append(['_index','_parent_index','visits','private notes'])
    for row in [(10,'1',2,SECRET),(11,1,0,SECRET),(12,2,1,SECRET),(13,99,1,SECRET)]:m.append(row)
    v=w.create_sheet(SHEETS[2]);v.append(['_index','_parent_index','private data'])
    for row in [(101,10,SECRET),(102,10,SECRET),(103,12,SECRET),(104,13,SECRET),(105,999,SECRET)]:v.append(row)
    if variant=='duplicate-root': h.append((1,2,SECRET))
    if variant=='duplicate-child':m.append((10,1,2,SECRET))
    if variant=='formula':m['B2']='=SECRET()'
    if variant=='bad-count':h['B2']='=' + SECRET
    if variant=='blank-row':m.append((None,None,None,SECRET));m.append((None,None,None,None))
    if variant=='extra':w.create_sheet('not mapped private label').append(['data',SECRET])
    if variant=='raw-error':m['B2']=True
    w.save(path)

class NativeTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix=SECRET);self.root=Path(self.tmp.name);self.p=self.root/(SECRET+'.xlsx');build(self.p)
    def tearDown(self):self.tmp.cleanup()
    def test_nested_counts(self):
        r=receipt(self.p,MAP);self.assertEqual([t['records'] for t in r['tables']],[3,4,5]);a,b=r['edges']
        self.assertEqual(a['direct_link_counts'],{'linked':3,'blank_link':0,'orphan':1,'ambiguous':0})
        self.assertEqual(b['direct_link_counts'],{'linked':4,'blank_link':0,'orphan':1,'ambiguous':0})
        self.assertEqual((b['linked_and_root_connected'],b['linked_but_upstream_unresolved']),(3,1))
        self.assertEqual(a['count_rule'],{'matched':3,'mismatched':0,'not_evaluable':0})
        self.assertEqual(b['count_rule'],{'matched':3,'mismatched':0,'not_evaluable':1})
        self.assertEqual(a['parents_without_direct_linked_child'],1)
        self.assertTrue(r['repeat_coverage'].startswith('unknown'))
    def test_duplicate_root_chain(self):
        build(self.p,'duplicate-root');r=receipt(self.p,MAP);a,b=r['edges']
        self.assertEqual(a['direct_link_counts']['ambiguous'],2)
        self.assertEqual(b['linked_and_root_connected'],1)
        self.assertEqual(b['linked_but_upstream_unresolved'],3)
    def test_duplicate_member(self):
        build(self.p,'duplicate-child');r=receipt(self.p,MAP)
        self.assertEqual(r['edges'][1]['direct_link_counts']['ambiguous'],2)
    def test_numeric_and_text_ids(self):
        self.assertEqual(receipt(self.p,MAP)['edges'][0]['direct_link_counts']['linked'],3)
    def test_formula_link_rejected(self):
        build(self.p,'formula')
        with self.assertRaisesRegex(InputError,'unsupported_link_cell'): receipt(self.p,MAP)
    def test_formula_count_unknown(self):
        build(self.p,'bad-count');r=receipt(self.p,MAP)
        self.assertEqual(r['edges'][0]['count_rule']['not_evaluable'],1)
    def test_blank_actual_record(self):
        build(self.p,'blank-row');r=receipt(self.p,MAP)
        self.assertEqual(r['tables'][1]['records'],5)
        self.assertEqual(r['edges'][0]['direct_link_counts']['blank_link'],1)
    def test_unmapped_sheet(self):
        build(self.p,'extra');r=receipt(self.p,MAP);self.assertEqual(r['unmapped_sheets'],1)
    def test_root_only_unknown(self):
        r=receipt(self.p,{'tables':[MAP['tables'][0]]});self.assertEqual(r['unmapped_sheets'],2);self.assertEqual(r['edges'],[])
    def test_bad_graph_rejected(self):
        m=json.loads(json.dumps(MAP));m['tables'][1]['parent']=2
        with self.assertRaisesRegex(InputError,'parent_must_precede_child'):receipt(self.p,m)
    def test_missing_sheet_rejected(self):
        m=json.loads(json.dumps(MAP));m['tables'][1]['sheet']=SECRET
        with self.assertRaisesRegex(InputError,'mapped_sheet_missing'):receipt(self.p,m)
    def test_privacy_result_and_error_paths(self):
        s=json.dumps(receipt(self.p,MAP));self.assertNotIn(SECRET,s)
        for sheet in SHEETS:self.assertNotIn(sheet,s)
        mapping=self.root/'map.json';mapping.write_text(json.dumps(MAP))
        out=self.root/'receipt.json';cmd=[sys.executable,'-m','fieldcheck_review',str(self.p),'--format','workbook','--detail-json','--mapping',str(mapping),'--output',str(out)]
        result=subprocess.run(cmd,capture_output=True);self.assertEqual(result.returncode,0);self.assertEqual(result.stdout.replace(b'\r\n',b'\n'),b'FieldCheck: review report written; coverage remains unknown.\n');self.assertEqual(result.stderr,b'')
        original=out.read_bytes()
        result=subprocess.run(cmd,capture_output=True);self.assertEqual(result.returncode,2);self.assertEqual(out.read_bytes(),original);self.assertNotIn(SECRET.encode(),result.stderr)
        out.unlink();build(self.p,'raw-error');result=subprocess.run(cmd,capture_output=True);self.assertEqual(result.returncode,2);self.assertFalse(out.exists());self.assertNotIn(SECRET.encode(),result.stderr)
        self.p.write_text(SECRET);result=subprocess.run(cmd,capture_output=True);self.assertEqual(result.returncode,2);self.assertFalse(out.exists());self.assertNotIn(SECRET.encode(),result.stderr)
    def test_input_unchanged(self):
        before=self.p.read_bytes();receipt(self.p,MAP);self.assertEqual(self.p.read_bytes(),before)
    def test_duplicate_header(self):
        from openpyxl import load_workbook
        w=load_workbook(self.p);w[SHEETS[0]]['D1']='_index';w.save(self.p)
        with self.assertRaisesRegex(InputError,'mapped_column_missing_or_duplicate'):receipt(self.p,MAP)

if __name__=='__main__':unittest.main()
