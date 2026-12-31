import csv
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from fieldcheck_review import roster_cli

ROOT=Path(__file__).resolve().parents[1]
BENCH=ROOT/'roster-evidence'

class RosterCliTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.d=Path(self.tmp.name)
        fx=json.loads((BENCH/'fixture.json').read_text(encoding="utf-8"))
        self.fx=fx
        self.source=self.d/'private-fictional-submissions.csv'
        self.roster=self.d/'private-fictional-roster.csv'
        with self.source.open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.writer(f)
            w.writerow(['sample_id','status','irrelevant'])
            for row in fx['submissions']:
                w.writerow([row['sample_id'],row['status'],'PRIVATE_PAYLOAD_NEVER_EXPOSE'])
        with self.roster.open('w',encoding='utf-8',newline='') as f:
            w=csv.writer(f)
            w.writerow(['expected_id'])
            w.writerows([[x] for x in fx['sample_roster']])
        self.orig=(self.source.read_bytes(),self.roster.read_bytes())
    def tearDown(self):
        self.tmp.cleanup()
    def runcli(self,out,*,roster=True,detail=False,source=None,extra=()):
        cmd=[sys.executable,'-m','fieldcheck_review.roster_cli',str(source or self.source),
             '--id-column','sample_id','--disposition-column','status','--output',str(out)]
        if roster:cmd+=['--roster',str(self.roster),'--roster-id-column','expected_id']
        if detail:cmd+=['--detail-json']
        cmd+=list(extra)
        return subprocess.run(cmd,cwd=ROOT,env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1'),capture_output=True,text=True)
    def assert_success(self,p):
        self.assertEqual(p.returncode,0,p.stderr)
        self.assertEqual(p.stdout,'FieldCheck roster: review saved.\n')
        self.assertEqual(p.stderr,'')
    def assert_refusal(self,p,out):
        self.assertEqual(p.returncode,2)
        self.assertEqual(p.stdout,'')
        self.assertNotIn(str(self.d),p.stderr)
        self.assertNotIn('S001',p.stderr)
        self.assertNotIn('PRIVATE_PAYLOAD',p.stderr)
        self.assertFalse(os.path.lexists(out))
    def test_default_report_exact_benchmark_both_roster_branches(self):
        expect=json.loads((BENCH/'expected.json').read_text(encoding="utf-8"))
        for has,key in [(True,'known_roster'),(False,'unknown_roster')]:
            out=self.d/(key+'.json')
            self.assert_success(self.runcli(out,roster=has))
            self.assertEqual(json.loads(out.read_text(encoding="utf-8")),expect[key]['public_report'])
        self.assertEqual((self.source.read_bytes(),self.roster.read_bytes()),self.orig)
    def test_private_detail_matches_independent_benchmark(self):
        out=self.d/'detail.json'
        self.assert_success(self.runcli(out,detail=True))
        raw=out.read_text(encoding="utf-8");doc=json.loads(raw)
        s=doc['local_review']['summary']
        self.assertEqual(s['coverage_ratio'],{'numerator':7,'denominator':8})
        self.assertEqual(s['distinct_complete_status'],6)
        self.assertEqual(s['unambiguous_complete_status'],5)
        self.assertEqual(s['duplicate_id_groups'],[[4,5]])
        self.assertEqual(s['unreceived_roster_positions'],[8])
        self.assertEqual(s['noncomplete_only_roster_positions'],[5])
        self.assertEqual(s['out_of_sample_row_positions'],[8])
        self.assertEqual(s['unknown_id_row_positions'],[9])
        self.assertEqual(s['submitted_rows'],10)
        self.assertEqual(doc['receipt']['submissions_sha256'],hashlib.sha256(self.orig[0]).hexdigest())
        for sid in self.fx['sample_roster']+['S099','PRIVATE_PAYLOAD_NEVER_EXPOSE',str(self.d)]:
            self.assertNotIn(sid,raw)
        if os.name=='posix':self.assertEqual(stat.S_IMODE(out.stat().st_mode)&0o077,0)
        repeat=self.d/'repeat.json'
        self.assert_success(self.runcli(repeat,detail=True))
        self.assertEqual(out.read_bytes(),repeat.read_bytes())
    def test_unknown_roster_detail_null_coverage(self):
        out=self.d/'unknown-detail.json'
        self.assert_success(self.runcli(out,roster=False,detail=True))
        s=json.loads(out.read_text(encoding="utf-8"))['local_review']['summary']
        self.assertIsNone(s['coverage_ratio'])
        self.assertIsNone(s['out_of_sample_row_positions'])
        self.assertEqual(s['duplicate_id_groups'],[[4,5]])
        self.assertEqual(s['unknown_id_row_positions'],[9])
    def test_existing_output_and_source_roster_unchanged(self):
        out=self.d/'existing.json';out.write_bytes(b'keep')
        p=self.runcli(out,detail=True)
        self.assertEqual(p.returncode,2)
        self.assertEqual(out.read_bytes(),b'keep')
        for same in [self.source,self.roster]:
            p=self.runcli(same,detail=True)
            self.assertEqual(p.returncode,2)
        self.assertEqual((self.source.read_bytes(),self.roster.read_bytes()),self.orig)
        self.assertEqual(list(self.d.glob('.fieldcheck-roster-*.tmp')),[])
    def test_invalid_utf8_nul_or_unterminated_quoted_field(self):
        for i,blob in enumerate([b'sample_id,status\n\xFF,complete',b'sample_id,status\nA\x00,complete',b'sample_id,status\n"PRIVATE_PAYLOAD']):
            src=self.d/f'bad-{i}.csv';src.write_bytes(blob)
            out=self.d/f'bad-{i}.json'
            self.assert_refusal(self.runcli(out,source=src,roster=False),out)
    def test_duplicate_header_missing_selection_and_oversize_field(self):
        for i,t in enumerate(['sample_id,status,status\nA,complete,complete\n','another,status\nA,complete\n',
                              'sample_id,status\n'+'X'*4097+',complete\n']):
            src=self.d/f'bad-header-{i}.csv';src.write_text(t)
            out=self.d/f'bad-header-{i}.json'
            self.assert_refusal(self.runcli(out,source=src,roster=False),out)
    def test_mismatched_width_rows_retained_and_quoted_multiline_logical_index(self):
        src=self.d/'logical.csv'
        src.write_text('sample_id,status,note\n"001",complete,"two\nlines"\nbroken\n\n002,noncontact,ok\n',encoding='utf-8')
        out=self.d/'logical.json'
        self.assert_success(self.runcli(out,roster=False,detail=True,source=src))
        s=json.loads(out.read_text(encoding="utf-8"))['local_review']['summary']
        self.assertEqual(s['submitted_rows'],4)
        self.assertEqual(s['malformed_row_positions'],[2,3])
        self.assertEqual(s['unknown_id_row_positions'],[2,3])
    def test_malformed_duplicate_and_empty_roster(self):
        out=self.d/'bad-roster.json'
        for text in ['expected_id\nPRIVATE_PAYLOAD\nPRIVATE_PAYLOAD\n','expected_id\n','expected_id\nA,extra\n']:
            self.roster.write_text(text)
            if text=='expected_id\n':
                new=self.d/'empty-roster.json'
                self.assert_success(self.runcli(new))
                self.assertEqual(json.loads(new.read_text(encoding="utf-8"))['coverage_status'],'empty_supplied_roster')
            else:self.assert_refusal(self.runcli(out),out)
    def test_explicit_disposition_no_unknown_payload_leak(self):
        src=self.d/'unknown.csv'
        src.write_text('sample_id,status\nS001,PRIVATE_PAYLOAD\nS002,COMPLETE\n',encoding='utf-8')
        out=self.d/'unknown-value.json'
        self.assert_success(self.runcli(out,detail=True,source=src))
        raw=out.read_text(encoding="utf-8");s=json.loads(raw)['local_review']['summary']
        self.assertEqual(s['received_distinct'],2)
        self.assertEqual(s['distinct_complete_status'],0)
        self.assertEqual(s['unknown_disposition_without_complete_roster_positions'],[1,2])
        self.assertNotIn('PRIVATE_PAYLOAD',raw)
    def test_malformed_args_are_sanitized(self):
        out=self.d/'bad-args.json'
        p=self.runcli(out,roster=False,extra=['--roster',str(self.roster)])
        self.assert_refusal(p,out)
        p=self.runcli(out,roster=False,extra=['--PRIVATE_PAYLOAD'])
        self.assert_refusal(p,out)
    def test_read_and_record_bounds_and_atomic_link_failure(self):
        with patch.object(roster_cli,'MAX_INPUT_BYTES',2):
            with self.assertRaises(roster_cli.InputError):
                roster_cli._read_snapshot(self.source)
        with patch.object(roster_cli,'MAX_ROWS',1):
            with self.assertRaises(roster_cli.InputError):
                roster_cli._csv_rows('A,B\nx,y\nv,w',('A','B'),roster_mode=False)
        dest=self.d/'never-written.json'
        with patch.object(roster_cli.os,'link',side_effect=OSError('PRIVATE_PAYLOAD')):
            with self.assertRaises(OSError):roster_cli.write_new(dest,'{}')
        self.assertFalse(dest.exists())
        self.assertEqual(list(self.d.glob('.fieldcheck-roster-*.tmp')),[])
    def test_atomic_collision_preserves_bytes_and_cleans_temp(self):
        dest=self.d/'existing-at-publish.json';dest.write_bytes(b'keep')
        with self.assertRaises(OSError):roster_cli.write_new(dest,'{}')
        self.assertEqual(dest.read_bytes(),b'keep')
        self.assertEqual(list(self.d.glob('.fieldcheck-roster-*.tmp')),[])

if __name__=='__main__':unittest.main()
