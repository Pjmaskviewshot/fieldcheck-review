import copy,json,subprocess,sys,tempfile,unittest
from pathlib import Path
from fieldcheck_review import odk_zip,workflow
ROOT=Path(__file__).resolve().parents[1]
def load(p):return json.loads((ROOT/p).read_text(encoding="utf-8"))
def receipt(p,m):return odk_zip.receipt(ROOT/p,load(m))
M='examples/odk-zip-mapping.json'
class WorkflowTests(unittest.TestCase):
 def setUp(self):
  self.old=receipt('examples/fictional-odk-shaped.zip',M)
  self.new=receipt('evidence/corrected-fictional.zip',M)
 def test_priority_and_ancestry(self):
  r=workflow.render(self.old)
  self.assertIn('REVIEW REQUIRED',r)
  self.assertIn('| P1 | 1 | 3 | Parent absent',r)
  self.assertIn('| P2 | 2 | 3 | Direct parent exists',r)
  self.assertIn('Coverage:** UNKNOWN',r)
 def test_compare_known_answer(self):
  r=workflow.render(self.new,self.old)
  self.assertIn('| Finding occurrences | 2 | 0 | -2 |',r)
  self.assertIn('SCOPE UNCONFIRMED',r)
  self.assertIn('No individual finding is marked resolved',r)
  self.assertEqual([e['linked_and_root_connected'] for e in self.new['edges']],[2,2])
  self.assertEqual(self.new['findings'],[])
 def test_changed_scope(self):
  m='evidence/native-mapping.json'
  a=receipt('evidence/all-input.zip',m); b=receipt('evidence/selected-input.zip',m)
  r=workflow.render(b,a)
  self.assertIn('SCOPE CHANGE POSSIBLE',r)
  self.assertIn('| Table 0 rows | 3 | 2 | -1 |',r)
 def test_identical_bytes(self):
  self.assertIn('IDENTICAL INPUT BYTES',workflow.render(self.old,self.old))
 def test_incompatible_schema_or_topology(self):
  m='evidence/native-mapping.json'
  with self.assertRaises(ValueError):workflow.render(receipt('evidence/all-input.zip',m),self.old)
 def test_safe_redaction(self):
  a=copy.deepcopy(self.old);a['input_sha256']='PRIVATE-DIGEST';a['findings'][0]['private']='PRIVATE-PATH'
  t=workflow.render(self.old,a)
  for x in ('PRIVATE-','CANARY_SECRET','survey-roster.csv','PARENT_KEY'): self.assertNotIn(x,t)
 def test_hidden_tail_invalid(self):
  a=copy.deepcopy(self.old);f=a['findings'][0].copy()
  a['findings']=[dict(f,csv_record=i+2) for i in range(200)]+[{'table':0,'csv_record':222,'kind':'INVALID'}]
  with self.assertRaises(ValueError):workflow.render(a)
 def test_duplicate_finding(self):
  a=copy.deepcopy(self.old);a['findings'].append(a['findings'][0])
  with self.assertRaises(ValueError):workflow.render(a)
 def test_root_only_unknown(self):
  a=copy.deepcopy(self.old);a['tables']=a['tables'][:1];a['edges']=[];a['findings']=[]
  self.assertIn('Coverage:** UNKNOWN',workflow.render(a))
 def test_cli_compare_readonly_and_no_site(self):
  with tempfile.TemporaryDirectory() as d:
   out=Path(d)/'report.md'; old=ROOT/'examples/fictional-odk-shaped.zip'; cur=ROOT/'evidence/corrected-fictional.zip'
   original=[old.read_bytes(),cur.read_bytes()]
   args=[sys.executable,'-S','-B','-m','fieldcheck_review',str(cur),'--format','odk-zip','--mapping',str(ROOT/M),'--workflow','--compare-before',str(old),'--output',str(out)]
   r=subprocess.run(args,cwd=ROOT,capture_output=True,text=True)
   self.assertEqual(r.returncode,0,r.stderr)
   self.assertIn('SCOPE UNCONFIRMED',out.read_text(encoding="utf-8"))
   self.assertEqual(original,[old.read_bytes(),cur.read_bytes()])
   content=out.read_bytes();r=subprocess.run(args,cwd=ROOT,capture_output=True,text=True)
   self.assertNotEqual(r.returncode,0);self.assertEqual(out.read_bytes(),content)
 def test_cli_incompatible_detail_mode(self):
  with tempfile.TemporaryDirectory() as d:
   out=Path(d)/'report.md'
   args=[sys.executable,'-B','-m','fieldcheck_review',str(ROOT/'examples/fictional-odk-shaped.zip'),'--format','odk-zip','--mapping',str(ROOT/M),'--workflow','--detail-json','--output',str(out)]
   r=subprocess.run(args,cwd=ROOT,capture_output=True,text=True)
   self.assertEqual(r.returncode,2);self.assertFalse(out.exists())
