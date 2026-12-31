"""Run from source root on an authorized desktop: actual Tk widgets, fictional files.

Dialogs auto-answer only in this test harness. No operator/usability certification.
"""
import json
import sys
import tempfile
import time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import tkinter as tk
from tkinter import ttk
from types import SimpleNamespace
from fieldcheck_review.gui import Desktop

def run():
    root=tk.Tk()
    try:
        with tempfile.TemporaryDirectory() as d:
            outputs=iter([str(Path(d)/"generic.json"),str(Path(d)/"private.json")])
            inputs=iter([str(ROOT/"roster-evidence/fictional-submissions.csv"),str(ROOT/"roster-evidence/fictional-roster.csv")])
            errors=[]
            fd=SimpleNamespace(askopenfilename=lambda **kwargs:next(inputs),asksaveasfilename=lambda **kwargs:next(outputs))
            mb=SimpleNamespace(askyesno=lambda *a,**kw:True,showerror=lambda *a,**kw:errors.append(a[0]))
            app=Desktop(root,tk,ttk,fd,mb)
            app.notebook.select(4);root.update()
            p=app.roster_panel
            assert app.notebook.tab(4,"text")=="Optional roster"
            def wait():
                deadline=time.monotonic()+20
                while app.busy and time.monotonic()<deadline:
                    root.update();time.sleep(.01)
                root.update()
                assert not app.busy and not errors
            app._action(lambda:p.choose("sub"));wait()
            app._action(lambda:p.choose("roster"));wait()
            assert str(p.boxes[0]["state"])=="readonly"
            p.ident.set("sample_id");p.disposition.set("status");p.roster_ident.set("expected_id")
            p.confirm.set(True);p.run.invoke();wait()
            assert "receipt: 7/8" in p.summary.get()
            assert p.tree.get_children()
            p.share.invoke();p.detail.invoke();root.update()
            generic=json.loads((Path(d)/"generic.json").read_text(encoding="utf-8"))
            detail=json.loads((Path(d)/"private.json").read_text(encoding="utf-8"))
            assert generic=={"aggregate_counts":None,"coverage_status":"suppressed_small_sample"}
            assert detail["local_review"]["summary"]["unreceived_roster_positions"]==[8]
            p.clear_roster();assert str(p.share["state"])=="disabled"
            p.confirm.set(True);p.run.invoke();wait()
            assert "UNKNOWN (no roster)" in p.summary.get()
            assert not errors
        print("PASS actual native Tk roster tab, selection, engine, both save modes, no-roster")
        return 0
    finally:root.destroy()
if __name__=="__main__":
    try:raise SystemExit(run())
    except tk.TclError:
        print("HOLD native Tk display unavailable")
        raise SystemExit(2)
