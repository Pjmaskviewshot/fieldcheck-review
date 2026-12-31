"""Optional roster workflow in the existing local-only desktop."""
from __future__ import annotations
from dataclasses import dataclass
import csv
import io
import json
import os
from pathlib import Path
from .gui_controller import GuiError
from .roster_cli import (_read_snapshot, _csv_rows, _valid_header, MAX_COLUMNS,
                         MAX_FIELD_CHARS, MAX_OUTPUT_BYTES, write_new)
from .roster_reconciliation import reconcile, DISPOSITIONS

@dataclass(frozen=True)
class Source:
    path: Path
    sha: str
    headers: tuple[str, ...]

def inspect_csv(path):
    """Headers and digest remain in local memory; never return row values."""
    try:
        path = Path(path)
        text, sha = _read_snapshot(path)
        old=csv.field_size_limit(MAX_FIELD_CHARS)
        try:
            h=next(csv.reader(io.StringIO(text,newline=""),strict=True),None)
        finally:
            csv.field_size_limit(old)
        if h is None or not 1<=len(h)<=MAX_COLUMNS or len(set(h))!=len(h) or any(not _valid_header(x) for x in h):
            raise ValueError()
        return Source(path,sha,tuple(h))
    except (OSError,ValueError,csv.Error,OverflowError):
        raise GuiError("roster_csv_invalid") from None

def run_review(sub, ident, disposition, roster, roster_ident):
    if sub is None or not ident or not disposition or ident == disposition:
        raise GuiError("roster_columns_required")
    if (ident not in sub.headers or disposition not in sub.headers or
        (roster is not None and roster_ident not in roster.headers) or
        (roster is None and roster_ident)):
        raise GuiError("roster_columns_required")
    try:
        s,sha=_read_snapshot(sub.path)
        if sha!=sub.sha: raise GuiError("roster_source_changed")
        rows=_csv_rows(s,(ident,disposition),roster_mode=False)
        planned=None
        if roster is not None:
            if sub.path.resolve()==roster.path.resolve() or sub.path.samefile(roster.path):
                raise GuiError("roster_same_file")
            t,sha=_read_snapshot(roster.path)
            if sha!=roster.sha:raise GuiError("roster_source_changed")
            planned=_csv_rows(t,(roster_ident,),roster_mode=True)
        return reconcile(rows,roster=planned)
    except GuiError:
        raise
    except (OSError,ValueError,csv.Error,OverflowError,RuntimeError):
        raise GuiError("roster_review_invalid") from None

def save_review(result, path, sources, detail=False):
    if result is None: raise GuiError("review_required")
    path=Path(path)
    if path.suffix.lower()!=".json":raise GuiError("roster_json_required")
    try:
        if os.path.lexists(path) or any(s.path.resolve()==path.resolve() for s in sources if s):
            raise GuiError("output_must_be_new")
        data={"scope":"supplied_roster_only_not_verified_study_coverage",
              "local_review":result.local_review} if detail else result.shareable
        payload=json.dumps(data,sort_keys=True,ensure_ascii=True,indent=2,allow_nan=False)+"\n"
        if len(payload.encode("utf-8"))>MAX_OUTPUT_BYTES:raise GuiError("roster_output_limit")
        write_new(path,payload)
    except FileExistsError:
        raise GuiError("output_must_be_new") from None
    except GuiError:
        raise
    except (OSError,ValueError,RuntimeError):
        raise GuiError("input_or_output_failed") from None

MESSAGES={
    "roster_csv_invalid":"Choose a trusted UTF-8 CSV with unique, valid headers. File size and field limits apply.",
    "roster_columns_required":"Select the submission ID and distinct disposition column; if using a roster, select its ID column.",
    "roster_source_changed":"Selected CSV bytes changed. Reselect and confirm the file before reviewing.",
    "roster_same_file":"Choose a separate independently supplied roster CSV, not the submissions file.",
    "roster_review_invalid":"Check CSV structure and limits. A roster needs exactly one valid unique ID per row. No report saved.",
    "roster_json_required":"Choose a new .json filename.",
    "roster_output_limit":"The report exceeds the local output limit; narrow the authorized scope.",
    "roster_confirmation_required":"Confirm authorized scope, column mapping and exact disposition values before running."
}

class RosterPanel:
    def __init__(self, desktop, frame):
        self.d=desktop; self.sub=None;self.roster=None;self.result=None
        self.gen=0
        tk,ttk=desktop.tk,desktop.ttk
        d=desktop
        d._heading(frame,"Optional sample roster review",
            "Reconcile a flat submissions CSV with a separately supplied sample roster. This is not proof of full study coverage, consent or valid interviews. No automatic edits.")
        box=ttk.LabelFrame(frame,text="1   Select authorized local CSV files",padding=8);box.pack(fill="x")
        for row,kind,label in [(0,"sub","Submissions"),(1,"roster","Expected sample (optional)")]:
            d._btn(box,"Choose "+label+"…",lambda kind=kind:self.choose(kind),grid={"row":row,"column":0,"sticky":"w","pady":2})
            var=tk.StringVar(value="Not selected")
            setattr(self,kind+"_status",var);ttk.Label(box,textvariable=var).grid(row=row,column=1,sticky="w",padx=10)
        d._btn(box,"Clear roster",self.clear_roster,grid={"row":1,"column":2,"sticky":"e"})
        box.columnconfigure(1,weight=1)
        fields=ttk.LabelFrame(frame,text="2   Select exact mapped column headers",padding=8);fields.pack(fill="x",pady=6)
        self.ident=tk.StringVar();self.disposition=tk.StringVar();self.roster_ident=tk.StringVar()
        self.boxes=[]
        for col,label,var in [(0,"Submission identifier",self.ident),(1,"Disposition/status",self.disposition),(2,"Expected roster identifier",self.roster_ident)]:
            ttk.Label(fields,text=label).grid(row=0,column=col,sticky="w",padx=4)
            w=ttk.Combobox(fields,textvariable=var,state="readonly",values=())
            w.grid(row=1,column=col,sticky="ew",padx=4)
            fields.columnconfigure(col,weight=1);self.boxes.append(w)
            var.trace_add("write",lambda *_:self.invalidate())
        ttk.Label(fields,text="Exact accepted dispositions: "+", ".join(sorted(DISPOSITIONS))+". Other values remain UNKNOWN; no inference or recoding.",wraplength=1000).grid(row=2,column=0,columnspan=3,sticky="w",pady=5)
        row=ttk.Frame(frame);row.pack(fill="x")
        self.confirm=tk.BooleanVar(value=False)
        ttk.Checkbutton(row,text="I checked the authorized scope, exact columns and disposition vocabulary.",variable=self.confirm).pack(anchor="w")
        bar=ttk.Frame(frame);bar.pack(fill="x")
        self.run=d._btn(bar,"Run roster review",self.review)
        self.share=d._btn(bar,"Save generic summary…",lambda:self.save(False))
        self.detail=d._btn(bar,"Save private positional review…",lambda:self.save(True))
        self.summary=tk.StringVar()
        ttk.Label(frame,textvariable=self.summary,wraplength=1000).pack(anchor="w",pady=5)
        self.tree=d._tree(frame,("source","position","review"),("Local source","Record position","Review item"),(160,130,550),6)
        ttk.Label(frame,text="Private findings: logical CSV records, numbered after header (not physical lines). Preview up to 200 affected positions; detailed local report includes all bounded records. Counts and positions may be sensitive. Nothing is shared automatically.",wraplength=1000).pack(anchor="w",pady=3)
        self.invalidate()
    def invalidate(self):
        self.gen+=1;self.result=None
        if hasattr(self,"confirm"):self.confirm.set(False)
        if hasattr(self,"summary"):
            self.summary.set("No current review. Study coverage UNKNOWN; select inputs and confirm.")
            self.d._fill(self.tree,[])
            self.share.configure(state="disabled");self.detail.configure(state="disabled")
    def choose(self,kind):
        path=self.d.fd.askopenfilename(parent=self.d.root,title="Select authorized local CSV",filetypes=[("CSV","*.csv")])
        if not path:return
        self._clear(kind)
        self.d._worker(lambda:inspect_csv(path),lambda s:self._selected(kind,s),"Reading bounded local CSV headers…")
    def _clear(self,kind):
        setattr(self,kind,None);getattr(self,kind+"_status").set("Not selected")
        for i,var in (((0,self.ident),(1,self.disposition)) if kind=="sub" else ((2,self.roster_ident),)):
            self.boxes[i].configure(values=());var.set("")
        self.invalidate()
    def clear_roster(self):self._clear("roster")
    def _selected(self,kind,source):
        setattr(self,kind,source)
        getattr(self,kind+"_status").set("Selected locally; "+str(len(source.headers))+" headers")
        for i in ((0,1) if kind=="sub" else (2,)):
            self.boxes[i].configure(values=source.headers)
        self.invalidate()
        self.d._status("CSV headers available locally. Select the exact columns and reconfirm.")
    def review(self):
        if not self.confirm.get():raise GuiError("roster_confirmation_required")
        args=(self.sub,self.ident.get(),self.disposition.get(),self.roster,self.roster_ident.get())
        self.invalidate();gen=self.gen
        self.d._worker(lambda:run_review(*args),lambda result:self._done(gen,result),"Reconciling supplied CSV records locally…")
    def _done(self,gen,result):
        if gen!=self.gen:return
        self.result=result
        s=result.local_review["summary"]
        cov=("Supplied-roster receipt: "+str(s["received_distinct"])+"/"+str(s["roster_size"])+"; distinct complete-status: "+str(s["distinct_complete_status"])+"; unambiguous complete-status: "+str(s["unambiguous_complete_status"])) if s["roster_size"] is not None else "Supplied-roster receipt: UNKNOWN (no roster)"
        self.summary.set(cov+" | Study coverage UNKNOWN | Submitted records: "+str(s["submitted_rows"])+" | Flagged records: "+str(s["rows_needing_identity_or_disposition_review"]))
        findings=[("Submissions",r["position"],", ".join(r["review"])) for r in result.local_review["rows"] if r["review"]]
        for key,label in [("unreceived_roster_positions","unreceived"),("noncomplete_only_roster_positions","noncomplete only"),("unknown_disposition_without_complete_roster_positions","unknown disposition without complete")]:
            findings.extend(("Roster",p,label) for p in (s[key] or []))
        self.d._fill(self.tree,findings[:200])
        self.summary.set(self.summary.get()+" | Showing "+str(min(200,len(findings)))+" of "+str(len(findings))+" review items")
        self.share.configure(state="normal");self.detail.configure(state="normal")
        self.d._status("Roster review complete. Results are local; no file saved or shared.")
    def save(self,detail):
        if self.result is None:raise GuiError("review_required")
        warning=("Positions and counts can disclose sensitive study information." if detail else
                 "The generic summary suppresses all detailed counts and positions; even its status may be sensitive.")
        if not self.d.mb.askyesno("Save new local JSON",warning+" Save to a trusted private directory? No sharing is performed.",parent=self.d.root):return
        path=self.d.fd.asksaveasfilename(parent=self.d.root,title="Choose a NEW local JSON report",defaultextension=".json",filetypes=[("JSON","*.json")],confirmoverwrite=False)
        if path:
            save_review(self.result,path,(self.sub,self.roster),detail)
            self.d._status("New local roster JSON saved. No input modified; nothing shared.")
