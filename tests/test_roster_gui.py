"""Fictional entry workflow; no display required for controller and callback tests."""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from fieldcheck_review.roster_gui import inspect_csv,run_review,save_review,RosterPanel
from fieldcheck_review.gui_controller import GuiError

ROOT=Path(__file__).resolve().parents[1]
SUB=ROOT/"roster-evidence/fictional-submissions.csv"
ROSTER=ROOT/"roster-evidence/fictional-roster.csv"

class V:
    def __init__(self,value=""): self.value=value;self.calls=[]
    def get(self):return self.value
    def set(self,value):
        self.value=value
        for fn in self.calls:fn()
    def trace_add(self,_,fn):self.calls.append(fn)
class W:
    def __init__(self,*args,**kwargs):self.cfg=kwargs
    def pack(self,**kwargs):pass
    def grid(self,**kwargs):pass
    def columnconfigure(self,*args,**kwargs):pass
    def configure(self,**kwargs):self.cfg.update(kwargs)

class DesktopDouble:
    def __init__(self,inputs):
        self.tk=SimpleNamespace(StringVar=V,BooleanVar=V)
        self.ttk=SimpleNamespace(LabelFrame=W,Label=W,Frame=W,Combobox=W,Checkbutton=W)
        self.root=None;self.inputs=iter(inputs);self.output=None
        self.fd=SimpleNamespace(askopenfilename=lambda **kw:next(self.inputs),asksaveasfilename=lambda **kw:self.output)
        self.mb=SimpleNamespace(askyesno=lambda *a,**kw:True)
    def _heading(self,*a):pass
    def _btn(self,*args,**kwargs):return W()
    def _tree(self,*args):return W()
    def _fill(self,tree,items):tree.items=list(items)
    def _status(self,msg):self.status=msg
    def _worker(self,fn,done,msg):done(fn())

class RosterGUI(unittest.TestCase):
    def inputs(self):
        return inspect_csv(SUB),inspect_csv(ROSTER)
    def test_expected_and_unknown(self):
        sub,roster=self.inputs()
        r=run_review(sub,"sample_id","status",roster,"expected_id")
        d=r.local_review["summary"]
        self.assertEqual((d["received_distinct"],d["roster_size"],d["distinct_complete_status"],d["unambiguous_complete_status"]),(7,8,6,5))
        self.assertEqual(d["duplicate_id_groups"],[[4,5]])
        self.assertEqual(d["unreceived_roster_positions"],[8])
        self.assertEqual(d["out_of_sample_row_positions"],[8])
        self.assertEqual(d["unknown_id_row_positions"],[9])
        a=run_review(sub,"sample_id","status",None,"").local_review["summary"]
        self.assertIsNone(a["received_distinct"]);self.assertIsNone(a["out_of_sample_row_positions"])
        self.assertEqual(a["duplicate_id_groups"],[[4,5]])
    def test_selection_no_guess(self):
        s,r=self.inputs()
        for args in [(s,"sample_id","sample_id",r,"expected_id"),(s,"sample_id","status",r,""),(s,"bad","status",None,""),(s,"sample_id","status",None,"expected_id")]:
            with self.assertRaisesRegex(GuiError,"roster_columns_required"):run_review(*args)
    def test_changed_and_same_file_fail(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"copy.csv";p.write_bytes(SUB.read_bytes());s=inspect_csv(p)
            with self.assertRaisesRegex(GuiError,"roster_same_file"):run_review(s,"sample_id","status",s,"sample_id")
            p.write_bytes(p.read_bytes()+b"S999,complete\n")
            with self.assertRaisesRegex(GuiError,"roster_source_changed"):run_review(s,"sample_id","status",None,"")
    def test_invalid_header_and_roster(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"a.csv";p.write_text("x,x\n1,2\n")
            with self.assertRaisesRegex(GuiError,"roster_csv_invalid"):inspect_csv(p)
            p.write_text("x\nA\nA\n");s=inspect_csv(p)
            with self.assertRaisesRegex(GuiError,"roster_review_invalid"):run_review(inspect_csv(SUB),"sample_id","status",s,"x")
    def test_private_and_generic_no_raw(self):
        s,r=self.inputs();result=run_review(s,"sample_id","status",r,"expected_id")
        with tempfile.TemporaryDirectory() as d:
            a=Path(d)/"share.json";b=Path(d)/"detail.json"
            save_review(result,a,(s,r));save_review(result,b,(s,r),True)
            self.assertEqual(json.loads(a.read_text()),{"aggregate_counts":None,"coverage_status":"suppressed_small_sample"})
            self.assertEqual(json.loads(b.read_text())["local_review"],result.local_review)
            for p in (a,b):
                for raw in ("S001","S099","sample_id","expected_id","fictional-submissions.csv"):
                    self.assertNotIn(raw,p.read_text())
            before=a.read_bytes()
            with self.assertRaisesRegex(GuiError,"output_must_be_new"):save_review(result,a,(s,r),True)
            self.assertEqual(a.read_bytes(),before)
    def test_panel_no_code_flow_and_invalidation(self):
        d=DesktopDouble([str(SUB),str(ROSTER)]);p=RosterPanel(d,W())
        p.choose("sub");p.choose("roster")
        self.assertEqual(p.boxes[0].cfg["values"],("sample_id","status"))
        self.assertEqual(p.ident.get(),"")
        p.ident.set("sample_id");p.disposition.set("status");p.roster_ident.set("expected_id")
        with self.assertRaisesRegex(GuiError,"roster_confirmation_required"):p.review()
        p.confirm.set(True);p.review()
        self.assertIn("receipt: 7/8",p.summary.get());self.assertIn(("Roster",8,"unreceived"),p.tree.items)
        self.assertIn(("Submissions",4,"duplicate_id"),p.tree.items)
        with tempfile.TemporaryDirectory() as tmp:
            d.output=Path(tmp)/"generic.json";p.save(False)
            self.assertEqual(json.loads(d.output.read_text())["aggregate_counts"],None)
        p.clear_roster()
        self.assertIsNone(p.result);self.assertEqual(p.share.cfg["state"],"disabled")
        p.confirm.set(True);p.review()
        self.assertIn("UNKNOWN (no roster)",p.summary.get())
    def test_stale_callback_not_restored(self):
        d=DesktopDouble([]);p=RosterPanel(d,W());g=p.gen
        p.invalidate();p._done(g,object());self.assertIsNone(p.result)

if __name__=="__main__":unittest.main()
