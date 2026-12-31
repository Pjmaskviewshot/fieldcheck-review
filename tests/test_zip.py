import tempfile, unittest, zipfile, json, subprocess, sys, warnings
from pathlib import Path
from fieldcheck_review.odk_zip import receipt, InputError
from fieldcheck_review.workbook import receipt as xlsx_receipt
from openpyxl import Workbook

M={'tables':[{'member':'survey.csv','key':'KEY'},
             {'member':'survey-roster.csv','key':'KEY','parent':0,'link':'PARENT_KEY'},
             {'member':'survey-roster-visits.csv','key':'KEY','parent':1,'link':'PARENT_KEY'}]}
D={'survey.csv':'KEY,meta-instanceID\na,ignored-a\nb,ignored-b\n',
   'survey-roster.csv':'KEY,PARENT_KEY\nr1,a\nr2,absent\n',
   'survey-roster-visits.csv':'KEY,PARENT_KEY\nv1,r1\nv2,r2\n',
   'audit.csv':'CANARY_SECRET,audit\n', 'media/attachment.txt':'CANARY_SECRET'}
class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.p=Path(self.tmp.name)/'archive.zip'
    def make(self,d):
        with zipfile.ZipFile(self.p,'w',zipfile.ZIP_DEFLATED) as z:
            for name,content in d.items(): z.writestr(name,content)
    def test_nested_and_ignored(self):
        self.make(D); r=receipt(self.p,M)
        self.assertEqual([x['records'] for x in r['tables']],[2,2,2])
        self.assertEqual([(e['direct_link_counts']['linked'],e['linked_and_root_connected']) for e in r['edges']],[(1,1),(2,1)])
        self.assertEqual(r['unmapped_members'],2)
        self.assertIn('unknown',r['repeat_coverage'])
        self.assertNotIn('CANARY_SECRET',json.dumps(r))
    def test_upstream_shaped_50(self):
        d={'survey.csv':'KEY,meta-instanceID\n'+''.join(f'p{i},m{i}\n' for i in range(50)),
           'survey-roster.csv':'KEY,PARENT_KEY\n'+''.join(f'r{i},p{i}\n' for i in range(50))}
        self.make(d); r=receipt(self.p,{'tables':M['tables'][:2]})
        self.assertEqual([t['records'] for t in r['tables']],[50,50])
        self.assertEqual(r['edges'][0]['linked_and_root_connected'],50)
    def test_header_only(self):
        self.make({'survey.csv':'KEY,meta-instanceID\n','audit.csv':'events\n'})
        r=receipt(self.p,{'tables':M['tables'][:1]})
        self.assertEqual(r['tables'][0]['records'],0); self.assertEqual(r['unmapped_members'],1)
        self.assertIn('unknown',r['repeat_coverage'])
    def test_parity(self):
        self.make(D); result=receipt(self.p,M)
        import csv,io
        w=Workbook(); w.remove(w.active)
        mapping={'tables':[]}
        for s in M['tables']:
            entry=dict(s); entry['sheet']=entry.pop('member')
            mapping['tables'].append(entry)
            ws=w.create_sheet(entry['sheet'])
            for row in csv.reader(io.StringIO(D[entry['sheet']])): ws.append(row)
        p=Path(self.tmp.name)/'fictional.xlsx'; w.save(p); x=xlsx_receipt(p,mapping)
        self.assertEqual(result['tables'],x['tables']); self.assertEqual(result['edges'],x['edges'])
        self.assertEqual(result['findings'],[{**{k:v for k,v in f.items() if k!='worksheet_row'},'csv_record':f['worksheet_row']} for f in x['findings']])
    def test_duplicate_parent(self):
        self.make({**D,'survey.csv':'KEY\na\na\nb\n'})
        r=receipt(self.p,M); self.assertEqual(r['edges'][0]['direct_link_counts']['ambiguous'],1)
        self.assertEqual(r['edges'][1]['linked_and_root_connected'],0)
    def test_count_rule(self):
        self.make({**D,'survey.csv':'KEY,Expected\na,2\nb,0\n'})
        m={'tables':[M['tables'][0],{**M['tables'][1],'expected_count':'Expected'},M['tables'][2]]}
        self.assertEqual(receipt(self.p,m)['edges'][0]['count_rule'],{'matched':1,'mismatched':1,'not_evaluable':0})
    def test_multiple_child_count_rule_edges(self):
        self.make({'survey.csv':'KEY,ExpectedA,ExpectedB\na,2,3\n','a.csv':'KEY,PARENT_KEY\nr1,a\n','b.csv':'KEY,PARENT_KEY\nr2,a\n'})
        m={'tables':[M['tables'][0],
          {'member':'a.csv','key':'KEY','parent':0,'link':'PARENT_KEY','expected_count':'ExpectedA'},
          {'member':'b.csv','key':'KEY','parent':0,'link':'PARENT_KEY','expected_count':'ExpectedB'}]}
        r=receipt(self.p,m)
        self.assertEqual([f['child_table'] for f in r['findings'] if f['kind']=='expected_count_mismatch'],[1,2])
    def test_duplicate_member(self):
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            with zipfile.ZipFile(self.p,'w') as z: z.writestr('survey.csv','KEY\na\n'); z.writestr('survey.csv','KEY\nb\n')
        with self.assertRaisesRegex(InputError,'duplicate_member'): receipt(self.p,{'tables':M['tables'][:1]})
    def test_missing_member(self):
        self.make({'survey.csv':'KEY\na\n'})
        with self.assertRaisesRegex(InputError,'mapped_member_missing'): receipt(self.p,M)
    def test_malformed(self):
        self.make({**D,'survey.csv':'KEY,thing\na\n'})
        with self.assertRaisesRegex(InputError,'malformed_csv_row'): receipt(self.p,M)
    def test_multiline(self):
        self.make({**D,'survey.csv':'KEY,notes\na,"hello\nworld"\nb,none\n'})
        self.assertEqual(receipt(self.p,M)['tables'][0]['records'],2)
    def test_cli_error_privacy(self):
        self.make({**D,'survey.csv':'CANARY_PRIVATE\na\n'})
        m=Path(self.tmp.name)/'CANARY_MAPPING.json'; m.write_text(json.dumps(M))
        o=Path(self.tmp.name)/'out.json'
        p=subprocess.run([sys.executable,'-m','fieldcheck_review',str(self.p),'--format','odk-zip','--detail-json','--mapping',str(m),'--output',str(o)],capture_output=True,text=True)
        self.assertEqual(p.returncode,2); self.assertFalse(o.exists())
        self.assertNotIn('CANARY',p.stdout+p.stderr)
    def test_existing_output(self):
        self.make(D)
        m=Path(self.tmp.name)/'mapping.json'; m.write_text(json.dumps(M))
        o=Path(self.tmp.name)/'out.json'; o.write_text('keep')
        p=subprocess.run([sys.executable,'-m','fieldcheck_review',str(self.p),'--format','odk-zip','--detail-json','--mapping',str(m),'--output',str(o)],capture_output=True)
        self.assertEqual(p.returncode,2); self.assertEqual(o.read_text(encoding="utf-8"),'keep')
if __name__=='__main__': unittest.main()
