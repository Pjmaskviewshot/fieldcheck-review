import io,json,subprocess,sys,unittest,tempfile,zipfile
from pathlib import Path
from unittest.mock import patch
from fieldcheck_review.schema import inspect_schema
from fieldcheck_review.workbook import InputError
ROOT=Path(__file__).resolve().parents[1]
class SchemaTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory()
  self.addCleanup(self.tmp.cleanup);self.d=Path(self.tmp.name)
 def make_zip(self,entries):
  p=self.d/'fixture.zip'
  with zipfile.ZipFile(p,'w') as z:
   for n,v in entries:z.writestr(n,v)
  return p
 def test_native_zip_example(self):
  p=ROOT/'evidence/all-input.zip';before=p.read_bytes()
  r=inspect_schema(p,'odk-zip')
  self.assertEqual(r['schema'],'fieldcheck-local-schema/1')
  self.assertTrue(r['relationship_confirmation_required'])
  self.assertEqual([(t['ordinal'],t['key_candidates'],t['link_candidates']) for t in r['tables']],[(0,['KEY'],[]),(1,['KEY'],['PARENT_KEY']),(2,['KEY'],['PARENT_KEY'])])
  self.assertNotIn('FICTION-SITE-A',json.dumps(r));self.assertEqual(before,p.read_bytes())
  for t in r['tables']:self.assertEqual(set(t),{'ordinal','name','columns','key_candidates','link_candidates'})
 def test_workbook_example(self):
  p=ROOT/'examples/fictional-nested.xlsx';before=p.read_bytes()
  r=inspect_schema(p,'workbook')
  self.assertEqual([len(t['columns']) for t in r['tables']],[3,4,3])
  self.assertEqual([t['link_candidates'] for t in r['tables']],[[],['_parent_index'],['_parent_index']])
  self.assertNotIn('FICTIONAL-CANARY',json.dumps(r));self.assertEqual(before,p.read_bytes())
 def test_no_heuristics_or_body_rows(self):
  p=self.make_zip([('first.csv','key,parent_key,SecretLabel\nROW-CANARY,foo,bar\n'),('second.csv','KEY,PARENT_KEY\nrow,foo\n')])
  r=inspect_schema(p,'odk-zip')
  self.assertEqual(r['tables'][0]['key_candidates'],[])
  self.assertNotIn('ROW-CANARY',json.dumps(r));self.assertEqual(r['tables'][1]['key_candidates'],['KEY'])
 def test_missing_files_and_wrong_format(self):
  with self.assertRaisesRegex(InputError,'schema_input_unavailable'):inspect_schema(self.d/'PRIVATE-PATH.zip','odk-zip')
  p=self.make_zip([('a.csv','KEY\na\n')])
  with self.assertRaisesRegex(InputError,'workbook_unsupported_package'):inspect_schema(p,'workbook')
  with self.assertRaisesRegex(InputError,'invalid_schema_format'):inspect_schema(p,'unknown')
 def test_duplicate_blank_control_header_refused(self):
  for data in ('KEY,KEY\na,b\n','KEY,\na,b\n','KEY,Name\x00\na,b\n'):
   p=self.make_zip([('a.csv',data)])
   with self.assertRaises(InputError):inspect_schema(p,'odk-zip')
 def test_header_character_budget(self):
  p=self.make_zip([('a.csv','KEY,'+'x'*100+'\n')])
  with patch('fieldcheck_review.schema.MAX_HEADER_CHARS',32):
   with self.assertRaisesRegex(InputError,'schema_header_limit'):inspect_schema(p,'odk-zip')
 def test_metadata_declared_budget(self):
  p=self.make_zip([('a.csv','KEY\na\n'),('b.csv','KEY\nb\n')])
  with patch('fieldcheck_review.schema.MAX_MAPPED_BYTES',3):
   with self.assertRaisesRegex(InputError,'mapped_data_too_large'):inspect_schema(p,'odk-zip')
 def test_unsafe_member(self):
  p=self.make_zip([('../escaped.csv','KEY\na\n')])
  with self.assertRaisesRegex(InputError,'schema_unsupported_member'):inspect_schema(p,'odk-zip')
 def test_invalid_xlsx_header(self):
  import openpyxl
  p=self.d/'a.xlsx';w=openpyxl.Workbook();ws=w.active;ws['A1']='KEY';ws['B1']='=1+1';w.save(p);w.close()
  with self.assertRaises(InputError):inspect_schema(p,'workbook')
 def test_wide_xlsx_header(self):
  import openpyxl
  p=self.d/'a.xlsx';w=openpyxl.Workbook();ws=w.active;ws.cell(1,1,'KEY');ws.cell(1,514,'last');w.save(p);w.close()
  with self.assertRaises(InputError):inspect_schema(p,'workbook')
 def test_cli_private_output_no_overwrite(self):
  p=self.make_zip([('private-label.csv','KEY,PARENT_KEY\nCANARY-PRIVATE-BODY,q\n')]);out=self.d/'header.json'
  cmd=[sys.executable,'-S','-B','-m','fieldcheck_review.schema',str(p),'--format','odk-zip','--output',str(out)]
  r=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True)
  self.assertEqual(r.returncode,0,r.stderr);self.assertNotIn('private-label',r.stdout+r.stderr)
  content=out.read_bytes();self.assertNotIn(b'CANARY-PRIVATE-BODY',content)
  self.assertIn(b'private-label.csv',content)
  r=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True)
  self.assertEqual(r.returncode,2);self.assertEqual(content,out.read_bytes())
 def test_malformed_header_no_body_certificate(self):
  p=self.make_zip([('a.csv','KEY,"unterminated\n')])
  with self.assertRaises(InputError):inspect_schema(p,'odk-zip')
