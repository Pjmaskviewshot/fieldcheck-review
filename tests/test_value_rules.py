import json,unittest,tempfile,subprocess,sys,copy
from pathlib import Path
from unittest.mock import patch
from fieldcheck_review import value_rules as v,odk_zip,workbook
ROOT=Path(__file__).resolve().parents[1]
D=ROOT/'rule-evidence'
def read(path):return json.loads(path.read_text(encoding="utf-8"))
def config(kind='required',**extra):return {'version':1,'rules':[{'table':0,'column':'x','type':kind,**extra}]}
class ValueRulesTests(unittest.TestCase):
 def test_known_independent_counts_positions(self):
  r=odk_zip.receipt(D/'fictional-audit.zip',read(D/'mapping.json'),read(D/'rules.json'))['value_rules']; e=read(D/'EXPECTED.json')
  self.assertEqual([q['counts'] for q in r['rules']],e['counts'])
  self.assertEqual(r['finding_occurrences'],e['finding_occurrences'])
  self.assertEqual(sorted([f['table'],f['position'],f['rule'],f['state'],f['reason']] for f in r['findings']),sorted(e['positions']))
 def test_blank_conditional_unknown_vs_skip(self):
  e=v.RuleEngine(config(when={'column':'c','equals':'yes'}),1)
  for n,condition in enumerate((None,v.UNKNOWN,'no','yes'),2):e.feed(0,n,lambda k:None if k=='x' else condition)
  self.assertEqual(e.finish()['rules'][0]['counts'],{'pass':0,'fail':1,'unknown':2,'not_applicable':1})
 def test_uniqueness_all_members_duplicate(self):
  e=v.RuleEngine(config('unique'),1)
  for i,x in enumerate(('a','b','a','a','A',None),2):e.feed(0,i,lambda _:x)
  r=e.finish()
  self.assertEqual(r['rules'][0]['counts'],{'pass':2,'fail':3,'unknown':1,'not_applicable':0})
  self.assertEqual([f['position'] for f in r['findings']],[2,4,5,7])
 def test_range_exact_and_invalid(self):
  e=v.RuleEngine(config('numeric_range',min='0.1',max='0.3'),1)
  for i,x in enumerate(('0.1','0.3','0.3000000000000000000000001','NaN','1e-2',None),2):e.feed(0,i,lambda _:x)
  self.assertEqual(e.finish()['rules'][0]['counts'],{'pass':2,'fail':3,'unknown':1,'not_applicable':0})
 def test_invalid_configs(self):
  for cfg in (None,{'version':True,'rules':[]},config('eval'),config('allowed',values=['a','a']),config('numeric_range',min='2',max='1'),config(when={'column':'x','equals':'','eval':'x'}),config(extra='x'),config('numeric_range',min='NaN',max='1')):
   with self.subTest(cfg=cfg):
    with self.assertRaises(v.RuleError):v.RuleEngine(cfg,1)
 def test_missing_columns(self):
  c=read(D/'rules.json');c['rules'][0]['column']='MISSING-PRIVATE'
  with self.assertRaisesRegex(workbook.InputError,'mapped_column_missing_or_duplicate'):odk_zip.receipt(D/'fictional-audit.zip',read(D/'mapping.json'),c)
 def test_evaluation_bound(self):
  e=v.RuleEngine(config(),1)
  with patch.object(v,'MAX_EVALUATIONS',1):
   e.feed(0,2,lambda _:None)
   with self.assertRaisesRegex(v.RuleError,'rule_evaluation_limit'):e.feed(0,3,lambda _:None)
 def test_findings_storage_limit_still_counts(self):
  e=v.RuleEngine(config(),1)
  with patch.object(v,'MAX_FINDINGS',1):
   for i in range(2,5):e.feed(0,i,lambda _:None)
  r=e.finish();self.assertEqual(r['finding_occurrences'],3);self.assertEqual(r['omitted_findings'],2)
 def test_workbook_formula_and_boolean_unknown(self):
  import openpyxl
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp)/'a.xlsx';w=openpyxl.Workbook();ws=w.active;ws.title='S';ws.append(['KEY','x','c'])
   for row in [('a','=1+1','yes'),('b',True,'yes'),('c',12,'yes'),('d',None,'no'),('e',None,'=1+1')]:ws.append(row)
   w.save(p);w.close()
   r=workbook.receipt(p,{'tables':[{'sheet':'S','key':'KEY'}]},config(when={'column':'c','equals':'yes'}))['value_rules']
   self.assertEqual(r['rules'][0]['counts'],{'pass':1,'fail':0,'unknown':3,'not_applicable':1})
 def test_cli_offline_privacy_and_readonly(self):
  with tempfile.TemporaryDirectory() as tmp:
   out=Path(tmp)/'review.md';src=D/'fictional-audit.zip';rules=D/'rules.json';before=[src.read_bytes(),rules.read_bytes()]
   args=[sys.executable,'-S','-B','-m','fieldcheck_review',str(src),'--format','odk-zip','--mapping',str(D/'mapping.json'),'--rules',str(rules),'--workflow','--output',str(out)]
   p=subprocess.run(args,cwd=ROOT,capture_output=True,text=True);self.assertEqual(p.returncode,0,p.stderr)
   txt=out.read_text(encoding="utf-8");self.assertIn('VALUE RULE REVIEW REQUIRED',txt)
   for token in ('PRIVATE_','SECRET-X','FICTION-A','ACTIVE','YELLOW','fictional-site.csv'):self.assertNotIn(token,txt+p.stdout+p.stderr)
   self.assertEqual(before,[src.read_bytes(),rules.read_bytes()])
   p=subprocess.run(args,cwd=ROOT,capture_output=True,text=True);self.assertEqual(p.returncode,2)
 def test_cli_invalid_json_and_compare_refused(self):
  with tempfile.TemporaryDirectory() as tmp:
   out=Path(tmp)/'review.md';bad=Path(tmp)/'bad.json'
   base=[sys.executable,'-S','-B','-m','fieldcheck_review',str(D/'fictional-audit.zip'),'--format','odk-zip','--mapping',str(D/'mapping.json'),'--output',str(out)]
   for text in ('null','{"version":1,"version":1,"rules":[]}','{"version":1,"rules":[{"table":0,"type":"eval","column":"SECRET"}]}'):
    bad.write_text(text);p=subprocess.run(base+['--rules',str(bad)],cwd=ROOT,capture_output=True,text=True)
    self.assertEqual(p.returncode,2,p.stderr);self.assertFalse(out.exists());self.assertNotIn('SECRET',p.stderr)
   p=subprocess.run(base+['--rules',str(D/'rules.json'),'--workflow','--compare-before',str(D/'fictional-audit.zip')],cwd=ROOT,capture_output=True,text=True)
   self.assertEqual(p.returncode,2);self.assertFalse(out.exists())
