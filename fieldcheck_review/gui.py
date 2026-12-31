"""Native local no-code FieldCheck desktop candidate.

Launch: python -m fieldcheck_review.gui. Tkinter only; no server or network.
Native OS and operator evidence is tracked separately from controller tests.
"""
from __future__ import annotations
import copy
import json
from pathlib import Path
import queue
import threading
from . import __version__
from .gui_controller import (
    Session, GuiError, make_rule, validate_mapping, validate_rules,
    inspect_local_schema, schema_available
)
from .__main__ import write_new
from .roster_gui import RosterPanel, MESSAGES

ERRORS={
 "invalid_mapping":"Check that each table, key and immediate-parent field is explicitly valid.",
 "parent_must_precede_child":"Select an earlier mapped table as parent.",
 "duplicate_sheet_mapping":"A source table must appear only once.",
 "mapping_column_conflict":"An identifier/link column cannot also be its expected count column.",
 "mapped_column_missing_or_duplicate":"A required column is missing or ambiguous. Inspect source headers and update the mapping.",
 "mapped_member_missing":"A mapped archive member is absent.",
 "mapped_sheet_missing":"A mapped worksheet is absent.",
 "invalid_rule_config":"Check the explicit rule's table, column, type, values/range and optional condition.",
 "rule_evaluation_limit":"The rule evaluation limit was exceeded; reduce authorized scope.",
 "mapping_required":"Complete the mapping before configuring rules.",
 "explicit_confirmation_required":"Confirm the mapping and rules explicitly before running.",
 "configuration_incomplete":"Choose the export, mapping and a deliberate rule choice.",
 "incompatible_report_options":"Recheck comparison is relationship-only in this version. Remove prior input or choose no value rules.",
 "confirmed_source_changed":"Selected source bytes changed after confirmation. Reconfirm the source and configuration.",
 "output_must_be_new":"Choose a new filename. FieldCheck will not overwrite an existing file or input.",
 "report_extension_required":"Reports must end in .md or .txt.",
 "review_required":"Run and inspect the current review before saving.",
 "schema_helper_unavailable":"Schema assistance is unavailable; enter exact local table/column names or import a mapping.",
 "source_read_failed":"The local source could not be read. Check access and choose an authorized trusted file.",
 "source_too_large":"The input exceeds the supported bounded source size.",
 "input_or_output_failed":"The operation could not be completed. No source modification was attempted."
}

ERRORS.update(MESSAGES)

def main():
    try:
        import tkinter as tk
        from tkinter import ttk,filedialog,messagebox
    except ImportError:
        print("FieldCheck: native_gui_unavailable")
        return 2
    try:
        root=tk.Tk()
    except tk.TclError:
        print("FieldCheck: native_gui_unavailable")
        return 2
    try:
        Desktop(root,tk,ttk,filedialog,messagebox)
        root.mainloop()
    except Exception:
        try:root.destroy()
        except Exception:pass
        print("FieldCheck: native_gui_initialization_failed")
        return 2
    return 0

class Desktop:
    def __init__(self,root,tk,ttk,filedialog,messagebox):
        self.root=root;self.tk=tk;self.ttk=ttk;self.fd=filedialog;self.mb=messagebox
        self.session=Session();self.schema=None;self.map_rows=[];self.rule_rows=[]
        self.results=None;self.busy=False;self.jobs=queue.Queue()
        root.title("FieldCheck Review | "+__version__)
        root.geometry("1140x820");root.minsize(850,640)
        root.configure(bg="#eff5f5")
        style=ttk.Style(root)
        if "clam" in style.theme_names():style.theme_use("clam")
        style.configure("TFrame",background="#f7faf9")
        style.configure("TLabel",background="#f7faf9",foreground="#183845",font=("TkDefaultFont",11))
        style.configure("Title.TLabel",font=("TkDefaultFont",19,"bold"),foreground="#124c50")
        style.configure("Subtitle.TLabel",foreground="#405e67")
        style.configure("Treeview",font=("TkDefaultFont",10),rowheight=27)
        style.configure("Treeview.Heading",font=("TkDefaultFont",10,"bold"))
        style.configure("TNotebook",background="#edf4f2")
        style.configure("TNotebook.Tab",padding=(17,10))
        style.configure("TButton",padding=7)
        head=ttk.Frame(root,padding=(18,14));head.pack(fill="x")
        ttk.Label(head,text="FieldCheck Review",style="Title.TLabel").pack(anchor="w")
        ttk.Label(head,text="Offline relationship and explicit value-rule review • local desktop",style="Subtitle.TLabel").pack(anchor="w")
        ttk.Label(head,text="Trusted authorized files only. No network, account or server. Overall study coverage always UNKNOWN; optional roster receipt is scoped. No automatic correction.",wraplength=1060).pack(anchor="w",pady=(4,0))
        self.status=tk.StringVar(value="Choose a local source export.")
        self.notebook=ttk.Notebook(root);self.notebook.pack(expand=True,fill="both",padx=18,pady=(0,8))
        self.pages=[ttk.Frame(self.notebook,padding=12) for _ in range(5)]
        for tab,label in zip(self.pages,("1  Source","2  Mapping","3  Explicit rules","4  Review","Optional roster")):self.notebook.add(tab,text=label)
        self._source_tab();self._mapping_tab();self._rules_tab();self._review_tab()
        self.roster_panel=RosterPanel(self,self.pages[4])
        ttk.Label(root,textvariable=self.status,wraplength=1090,anchor="w").pack(fill="x",padx=18,pady=(0,10))
        self.root.protocol("WM_DELETE_WINDOW",self._close)
    def _status(self,s):self.status.set(s)
    def _error(self,code):
        self._status("Review blocked: "+code)
        self.mb.showerror("FieldCheck — review blocked",ERRORS.get(code,"This operation was refused; check the authorized input and explicit configuration.")+"\n\nCode: "+code,parent=self.root)
    def _action(self,fn):
        if self.busy:
            self._status("Please wait for the local review or schema reading to finish.");return
        try:fn()
        except GuiError as e:self._error(e.code)
        except Exception:self._error("input_or_output_failed")
    def _btn(self,parent,label,fn,**kwargs):
        w=self.ttk.Button(parent,text=label,command=lambda:self._action(fn))
        if "grid" in kwargs:w.grid(**kwargs["grid"])
        else:w.pack(**kwargs.get("pack",{"side":"left","padx":(0,8),"pady":3}))
        return w
    def _label(self,parent,s,**kwargs):
        return self.ttk.Label(parent,text=s,**kwargs)
    def _heading(self,parent,title,body):
        self._label(parent,title,style="Title.TLabel").pack(anchor="w")
        self._label(parent,body,wraplength=1050,style="Subtitle.TLabel").pack(anchor="w",pady=(4,12))
    def _tree(self,parent,columns,heads,widths=(),height=7):
        frame=self.ttk.Frame(parent);frame.pack(fill="both",expand=True,pady=(6,6))
        frame.rowconfigure(0,weight=1);frame.columnconfigure(0,weight=1)
        tree=self.ttk.Treeview(frame,columns=columns,show="headings",selectmode="browse",height=height)
        for i,(c,h) in enumerate(zip(columns,heads)):
            tree.heading(c,text=h)
            tree.column(c,width=widths[i] if widths else 150,minwidth=70,stretch=True,anchor="w")
        vs=self.ttk.Scrollbar(frame,orient="vertical",command=tree.yview)
        hs=self.ttk.Scrollbar(frame,orient="horizontal",command=tree.xview)
        tree.configure(yscrollcommand=vs.set,xscrollcommand=hs.set)
        tree.grid(row=0,column=0,sticky="nsew");vs.grid(row=0,column=1,sticky="ns");hs.grid(row=1,column=0,sticky="ew")
        return tree
    @staticmethod
    def _fill(tree,items):
        tree.delete(*tree.get_children())
        for i,row in enumerate(items):tree.insert("","end",iid=str(i),values=row)
    def _entry(self,frame,label,var,row,col,values=None):
        self._label(frame,label).grid(row=row,column=col,sticky="w",padx=(0,10),pady=(5,0))
        if values is None:
            widget=self.ttk.Entry(frame,textvariable=var)
        else:
            widget=self.ttk.Combobox(frame,textvariable=var,values=values)
        widget.grid(row=row+1,column=col,sticky="ew",padx=(0,10),pady=(1,6))
        frame.columnconfigure(col,weight=1)
        return widget
    def _goto(self,i):
        self.notebook.select(i)
    def _invalidate_visual(self):
        self.results=None
        self.map_confirm.set(False);self.rule_confirm.set(False)
        self.review_summary.set("Run a confirmed review to view results. Coverage is unknown.")
        self._set_text(self.full_text,"");self._set_text(self.aggregate_text,"")
        self._fill(self.rel_tree,[]);self._fill(self.find_tree,[]);self._fill(self.rule_result_tree,[]);self._fill(self.rule_find_tree,[])
        self.filter_summary.set("No review loaded.")
        self.rule_position_summary.set("No explicit-rule review loaded.")
        self.save_full.configure(state="disabled");self.save_aggregate.configure(state="disabled")
    def _source_tab(self):
        p=self.pages[0]
        self._heading(p,"Select a trusted local export","Choose the source and format explicitly. Inspect local header names before mapping; no data values are displayed.")
        row=self.ttk.Frame(p);row.pack(fill="x")
        self.fmt=self.tk.StringVar(value="odk-zip")
        self._label(row,"Source format:").pack(side="left",padx=(0,8))
        box=self.ttk.Combobox(row,textvariable=self.fmt,values=("odk-zip","workbook"),state="readonly",width=18)
        box.pack(side="left",padx=(0,12))
        box.bind("<<ComboboxSelected>>",lambda _:self._action(self._change_format))
        self._btn(row,"Choose local export…",self._choose_source)
        self._btn(row,"Inspect local schema",self._inspect)
        self.source_label=self.tk.StringVar(value="No source selected.")
        self._label(p,"").pack(anchor="w")
        self.ttk.Label(p,textvariable=self.source_label,wraplength=950).pack(anchor="w",pady=(4,6))
        priorrow=self.ttk.Frame(p);priorrow.pack(fill="x",pady=3)
        self._btn(priorrow,"Choose prior export (relationship recheck)…",self._choose_prior)
        self._btn(priorrow,"Clear prior",self._clear_prior)
        self.prior_label=self.tk.StringVar(value="No prior export; no recheck.")
        self.ttk.Label(p,textvariable=self.prior_label,wraplength=950).pack(anchor="w")
        self._label(p,"Schema assistant proposes column candidates only. Confirm all names, relationships and optional counts yourself.",wraplength=1000).pack(anchor="w",pady=(12,2))
        self.schema_tree=self._tree(p,("ord","name","cols","keys","links"),("Ordinal","Local table/member name","Local columns","Key candidates only","Link candidates only"),(65,230,330,180,180),7)
        self._btn(p,"Continue to mapping →",lambda:self._goto(1),pack={"side":"right","pady":4})
    def _set_source(self,path,fmt):
        old=self.session.fmt
        self.session.set_source(path,fmt);self.schema=None;self._fill(self.schema_tree,[])
        for box in (self.map_name_box,self.map_key_box,self.map_link_box,self.map_count_box,
                    self.rule_col_box,self.when_col_box):box.configure(values=())
        if old!=fmt:self.map_rows=[];self.rule_rows=[]
        self._refresh_mapping();self._refresh_rules();self._invalidate_visual()
        self.source_label.set("Selected local source: "+Path(path).name+" ("+fmt+")")
        self._status("Local source selected. Mapping and rule confirmations required.")
    def _choose_source(self):
        types=[("ODK CSV archive","*.zip")] if self.fmt.get()=="odk-zip" else [("Workbook","*.xlsx")]
        path=self.fd.askopenfilename(parent=self.root,title="Select trusted authorized local export",filetypes=types)
        if path:self._set_source(path,self.fmt.get())
    def _change_format(self):
        if self.session.source is not None:self._set_source(self.session.source,self.fmt.get())
    def _choose_prior(self):
        f=[("ODK CSV archive","*.zip")] if self.fmt.get()=="odk-zip" else [("Workbook","*.xlsx")]
        path=self.fd.askopenfilename(parent=self.root,title="Local prior export (same explicit mapping)",filetypes=f)
        if path:
            self.session.set_prior(path);self.prior_label.set("Prior selected: "+Path(path).name)
            self._invalidate_visual()
    def _clear_prior(self):
        self.session.set_prior(None);self.prior_label.set("No prior export; no recheck.");self._invalidate_visual()
    def _inspect(self):
        if not schema_available():raise GuiError("schema_helper_unavailable")
        if self.session.source is None:raise GuiError("configuration_incomplete")
        self._worker(lambda:inspect_local_schema(self.session.source,self.session.fmt),self._schema_done,"Reading bounded local header schema…")
    def _schema_done(self,s):
        self.schema=s
        self._fill(self.schema_tree,[(t["ordinal"],t["name"]," | ".join(t["columns"])," | ".join(t["key_candidates"])," | ".join(t["link_candidates"])) for t in s["tables"]])
        self.map_name_box.configure(values=tuple(t["name"] for t in s["tables"]))
        self._status("Header schema available privately. No relationships or declared counts inferred.")
    def _mapping_tab(self):
        p=self.pages[1]
        self._heading(p,"Confirm exact local mapping","Root table first; every child names an earlier immediate parent. Select or enter exact headers. Declared count lives in the parent and must genuinely exist.")
        action=self.ttk.Frame(p);action.pack(fill="x")
        self._btn(action,"Import private mapping JSON…",self._import_mapping)
        self._btn(action,"Save private mapping JSON…",self._save_mapping)
        fields=self.ttk.LabelFrame(p,text="Add or replace mapped table",padding=10);fields.pack(fill="x",pady=5)
        self.map_name=self.tk.StringVar();self.map_key=self.tk.StringVar();self.map_parent=self.tk.StringVar()
        self.map_link=self.tk.StringVar();self.map_count=self.tk.StringVar()
        self.map_name_box=self._entry(fields,"Exact table/member name",self.map_name,0,0,())
        self.map_key_box=self._entry(fields,"Identifier column",self.map_key,0,1,())
        self.map_parent_box=self._entry(fields,"Immediate parent ordinal (blank for root)",self.map_parent,0,2,())
        self.map_link_box=self._entry(fields,"Parent link column (blank for root)",self.map_link,2,0,())
        self.map_count_box=self._entry(fields,"Optional declared count in parent",self.map_count,2,1,())
        self.map_name_box.bind("<<ComboboxSelected>>",lambda _:self._update_column_choices())
        self.map_name_box.bind("<FocusOut>",lambda _:self._update_column_choices())
        self.map_parent_box.bind("<<ComboboxSelected>>",lambda _:self._update_column_choices())
        self.map_parent_box.bind("<FocusOut>",lambda _:self._update_column_choices())
        actions=self.ttk.Frame(p);actions.pack(fill="x")
        for label,fn in [("Add table",self._add_table),("Load selected into editor",self._load_table),("Replace selected",self._replace_table),("Remove last",self._remove_table)]:
            self._btn(actions,label,fn)
        self.map_tree=self._tree(p,("n","name","key","par","link","count"),("Mapped ordinal","Local member/sheet","Key column","Parent","Link column","Declared count"),(85,240,170,75,170,170),7)
        self._label(p,"Local mapping names may be sensitive. They are excluded from standard and aggregate review reports. A parent with no children is not inherently a failure.",wraplength=1000).pack(anchor="w",pady=5)
        self._btn(p,"Continue to explicit value rules →",lambda:self._goto(2),pack={"side":"right"})
    def _member_key(self):
        fmt=self.session.fmt
        if fmt not in ("workbook","odk-zip"):raise GuiError("invalid_format")
        return "member" if fmt=="odk-zip" else "sheet"
    def _mapping_dict(self,rows):
        return {"tables":copy.deepcopy(rows)}
    def _update_column_choices(self):
        if self.schema is None:return
        names={t["name"]:t["columns"] for t in self.schema["tables"]}
        cols=names.get(self.map_name.get(),[])
        self.map_key_box.configure(values=cols);self.map_link_box.configure(values=cols)
        try:parent=int(self.map_parent.get())
        except ValueError:return
        if 0<=parent<len(self.map_rows):
            self.map_count_box.configure(values=names.get(self.map_rows[parent][self._member_key()],[]))
    def _row_from_editor(self,index):
        r={self._member_key():self.map_name.get(),"key":self.map_key.get()}
        if index:
            try:parent=int(self.map_parent.get())
            except ValueError:raise GuiError("invalid_mapping") from None
            r.update(parent=parent,link=self.map_link.get())
            if self.map_count.get():r["expected_count"]=self.map_count.get()
        elif any((self.map_parent.get(),self.map_link.get(),self.map_count.get())):
            raise GuiError("invalid_mapping")
        return r
    def _set_mapping_rows(self,rows):
        key=self._member_key()
        self.session.set_mapping(self._mapping_dict(rows))
        self.map_rows=copy.deepcopy(rows)
        if self.session.rules is None:self.rule_rows=[]
        self._refresh_mapping();self._refresh_rules();self._invalidate_visual()
        self._status("Mapping configured. Confirm again and deliberately choose value rules or no rules.")
    def _add_table(self):
        rows=copy.deepcopy(self.map_rows);rows.append(self._row_from_editor(len(rows)));self._set_mapping_rows(rows)
    def _selected_map(self):
        s=self.map_tree.selection()
        if not s:raise GuiError("mapping_required")
        return int(s[0])
    def _load_table(self):
        r=self.map_rows[self._selected_map()]
        self.map_name.set(r[self._member_key()]);self.map_key.set(r["key"])
        self.map_parent.set(str(r["parent"]) if "parent" in r else "")
        self.map_link.set(r.get("link",""));self.map_count.set(r.get("expected_count",""))
        self._update_column_choices()
    def _replace_table(self):
        i=self._selected_map();rows=copy.deepcopy(self.map_rows);rows[i]=self._row_from_editor(i);self._set_mapping_rows(rows)
    def _remove_table(self):
        if len(self.map_rows)<2:raise GuiError("mapping_required")
        self._set_mapping_rows(self.map_rows[:-1])
    def _refresh_mapping(self):
        if not hasattr(self,"map_tree"):return
        key="member" if self.session.fmt=="odk-zip" else "sheet"
        rows=[(i,r.get(key,""),r["key"],r.get("parent","—"),r.get("link","—"),r.get("expected_count","Not supplied")) for i,r in enumerate(self.map_rows)]
        self._fill(self.map_tree,rows)
        self.map_parent_box.configure(values=tuple(str(i) for i in range(len(rows))))
    def _import_mapping(self):
        path=self.fd.askopenfilename(parent=self.root,title="Import trusted private mapping",filetypes=[("JSON","*.json")])
        if path:
            self.session.import_mapping(path);self.map_rows=copy.deepcopy(self.session.mapping["tables"])
            if self.session.rules is None:self.rule_rows=[]
            self._refresh_mapping();self._refresh_rules();self._invalidate_visual()
            self._status("Mapping loaded privately. Review exact fields before confirmation.")
    def _save_private_config(self,data,title):
        if data is None:raise GuiError("configuration_incomplete")
        if not self.mb.askyesno("Private configuration","This config includes local names or rule literals. Keep it private. Save to a new local JSON file?",parent=self.root):return
        path=self.fd.asksaveasfilename(parent=self.root,title=title,defaultextension=".json",filetypes=[("JSON","*.json")])
        if not path:return
        p=Path(path)
        if p.exists() or p.is_symlink():raise GuiError("output_must_be_new")
        if p.suffix.lower()!=".json":raise GuiError("configuration_extension_required")
        try:write_new(p,json.dumps(data,ensure_ascii=False,indent=2)+"\n")
        except FileExistsError:raise GuiError("output_must_be_new") from None
        self._status("Private configuration written to new local file. It was not shared.")
    def _save_mapping(self):
        self._save_private_config(self.session.mapping,"Save new private mapping")
    def _rules_tab(self):
        p=self.pages[2]
        self._heading(p,"Configure explicit value rules","Add declarative checks for mapped rows or deliberately choose no rules. Conditional equality is not XLSForm relevance; unknown is never pass.")
        action=self.ttk.Frame(p);action.pack(fill="x")
        self._btn(action,"No explicit value rules",self._no_rules)
        self._btn(action,"Import private rule JSON…",self._import_rules)
        self._btn(action,"Save private rule JSON…",self._save_rules)
        self.rules_status=self.tk.StringVar(value="Rule choice not yet made.")
        self.ttk.Label(p,textvariable=self.rules_status).pack(anchor="w",pady=(5,2))
        f=self.ttk.LabelFrame(p,text="Build an explicit rule (optional condition)",padding=10);f.pack(fill="x",pady=4)
        self.rule_table=self.tk.StringVar();self.rule_column=self.tk.StringVar();self.rule_type=self.tk.StringVar(value="required")
        self.rule_min=self.tk.StringVar();self.rule_max=self.tk.StringVar();self.when_column=self.tk.StringVar();self.when_equals=self.tk.StringVar()
        self.rule_table_box=self._entry(f,"Mapped table ordinal",self.rule_table,0,0,())
        self.rule_col_box=self._entry(f,"Exact column",self.rule_column,0,1,())
        self.rule_kind_box=self._entry(f,"Rule type",self.rule_type,0,2,("required","allowed","numeric_range","unique"))
        self._entry(f,"Range min (numeric_range)",self.rule_min,2,0)
        self._entry(f,"Range max (numeric_range)",self.rule_max,2,1)
        self._label(f,"Allowed values, one per line (allowed)").grid(row=2,column=2,sticky="w")
        self.allowed=self.tk.Text(f,height=3,width=24,wrap="none");self.allowed.grid(row=3,column=2,sticky="ew",padx=(0,10),pady=(1,6))
        self.when_col_box=self._entry(f,"Condition column (optional)",self.when_column,4,0,())
        self._entry(f,"Condition equals literal (optional)",self.when_equals,4,1)
        self.rule_table_box.bind("<<ComboboxSelected>>",lambda _:self._update_rule_choices())
        self.rule_table_box.bind("<FocusOut>",lambda _:self._update_rule_choices())
        a=self.ttk.Frame(p);a.pack(fill="x")
        self._btn(a,"Add rule",self._add_rule)
        self._btn(a,"Load selected into editor",self._load_rule)
        self._btn(a,"Replace selected",self._replace_rule)
        self._btn(a,"Remove selected",self._remove_rule)
        self.rule_tree=self._tree(p,("n","table","type","column","condition","config"),("Rule ordinal","Table","Rule type","Local column","Condition","Local parameters"),(85,65,145,185,160,270),6)
        self._label(p,"Rule literals remain in your private configuration and are excluded from the standard and aggregate reports. For recheck with prior export select no value rules.",wraplength=1000).pack(anchor="w",pady=3)
        self._btn(p,"Continue to review →",lambda:self._goto(3),pack={"side":"right"})
    def _update_rule_choices(self):
        if self.schema is None:return
        try:i=int(self.rule_table.get())
        except ValueError:return
        if not 0<=i<len(self.map_rows):return
        name=self.map_rows[i][self._member_key()]
        cols=next((t["columns"] for t in self.schema["tables"] if t["name"]==name),[])
        self.rule_col_box.configure(values=cols);self.when_col_box.configure(values=cols)
    def _new_rule(self):
        try:t=int(self.rule_table.get())
        except ValueError:raise GuiError("invalid_rule_config") from None
        return make_rule(t,self.rule_column.get(),self.rule_type.get(),
            allowed_values=self.allowed.get("1.0","end-1c").splitlines(),
            minimum=self.rule_min.get(),maximum=self.rule_max.get(),
            when_column=self.when_column.get(),when_equals=self.when_equals.get())
    def _set_rule_rows(self,rows):
        self.session.set_rules({"version":1,"rules":rows} if rows else None)
        self.rule_rows=copy.deepcopy(rows);self._refresh_rules();self._invalidate_visual()
        self._status("Explicit rule choice configured. Confirm before review.")
    def _add_rule(self):
        rows=copy.deepcopy(self.rule_rows);rows.append(self._new_rule());self._set_rule_rows(rows)
    def _selected_rule(self):
        s=self.rule_tree.selection()
        if not s:raise GuiError("invalid_rule_config")
        return int(s[0])
    def _load_rule(self):
        r=self.rule_rows[self._selected_rule()]
        self.rule_table.set(str(r["table"]));self.rule_column.set(r["column"]);self.rule_type.set(r["type"])
        self.rule_min.set(r.get("min",""));self.rule_max.set(r.get("max",""))
        self.allowed.delete("1.0","end");self.allowed.insert("1.0","\n".join(r.get("values",[])))
        self.when_column.set(r.get("when",{}).get("column",""));self.when_equals.set(r.get("when",{}).get("equals",""))
        self._update_rule_choices()
    def _replace_rule(self):
        rows=copy.deepcopy(self.rule_rows);rows[self._selected_rule()]=self._new_rule();self._set_rule_rows(rows)
    def _remove_rule(self):
        rows=copy.deepcopy(self.rule_rows);rows.pop(self._selected_rule());self._set_rule_rows(rows)
    def _no_rules(self):self._set_rule_rows([])
    def _import_rules(self):
        path=self.fd.askopenfilename(parent=self.root,title="Import trusted private rule configuration",filetypes=[("JSON","*.json")])
        if path:
            self.session.import_rules(path);self.rule_rows=copy.deepcopy(self.session.rules["rules"]);self._refresh_rules();self._invalidate_visual()
            self._status("Private rules loaded. Inspect before confirmation.")
    def _save_rules(self):
        self._save_private_config(self.session.rules,"Save new private value rules")
    def _refresh_rules(self):
        if not hasattr(self,"rule_tree"):return
        self.rule_table_box.configure(values=tuple(str(i) for i in range(len(self.map_rows))))
        rows=[]
        for i,r in enumerate(self.rule_rows):
            cfg=" | ".join(r["values"]) if r["type"]=="allowed" else \
                r.get("min","")+" … "+r.get("max","") if r["type"]=="numeric_range" else "—"
            cond=r.get("when",{})
            rows.append((i,r["table"],r["type"],r["column"],cond.get("column","")+" = "+cond.get("equals","") if cond else "—",cfg))
        self._fill(self.rule_tree,rows)
        self.rules_status.set("Rule choice not yet made." if not self.session.rules_chosen else
                f"{len(rows)} explicit rules configured." if rows else "No explicit value rules selected; no value-rule conclusions.")
    def _review_tab(self):
        p=self.pages[3]
        self._heading(p,"Run and review locally","Confirm the explicit mapping and rule choice, then run the real local engine. P1/P2 indicate review order, not severity. No source edits.")
        self.map_confirm=self.tk.BooleanVar(value=False);self.rule_confirm=self.tk.BooleanVar(value=False)
        self.ttk.Checkbutton(p,text="I checked the exact table/identifier/link mapping and declared counts with the authorized scope.",variable=self.map_confirm).pack(anchor="w")
        self.ttk.Checkbutton(p,text="I checked the explicit value rules (or deliberately selected none). This is not a complete survey audit.",variable=self.rule_confirm).pack(anchor="w")
        bar=self.ttk.Frame(p);bar.pack(fill="x",pady=5)
        self.run_button=self._btn(bar,"Run private review",self._run_review)
        self.save_full=self._btn(bar,"Save full review…",lambda:self._save_result(False))
        self.save_aggregate=self._btn(bar,"Save aggregate preview…",lambda:self._save_result(True))
        self.save_full.configure(state="disabled");self.save_aggregate.configure(state="disabled")
        self.review_summary=self.tk.StringVar(value="Run a confirmed review. Coverage is unknown.")
        self.ttk.Label(p,textvariable=self.review_summary,wraplength=1000,style="Subtitle.TLabel").pack(anchor="w",pady=(4,8))
        tabs=self.ttk.Notebook(p);tabs.pack(expand=True,fill="both")
        a,b,c,d,e=[self.ttk.Frame(tabs,padding=4) for _ in range(5)]
        for tab,title in zip((a,b,c,d,e),("Relationships","Triage queue","Value-rule review","Full local report","Aggregate preview")):tabs.add(tab,text=title)
        self.rel_tree=self._tree(a,("edge","root","direct","problems","unresolved","without","count"),
          ("Parent → child","Unique root","Direct links","Direct problems","Ancestry unresolved","Parents no child","Declared count m / x / ?"),(100,100,90,100,140,140,190),8)
        self._label(a,"No-child parents alone are not failures. Unknown coverage remains even if all links match.",wraplength=950).pack(anchor="w",pady=4)
        filt=self.ttk.Frame(b);filt.pack(fill="x",pady=4)
        self.filter_priority=self.tk.StringVar(value="All");self.filter_table=self.tk.StringVar(value="All");self.filter_text=self.tk.StringVar()
        self._label(filt,"Review order").pack(side="left")
        fp=self.ttk.Combobox(filt,textvariable=self.filter_priority,values=("All","P1","P2"),state="readonly",width=7);fp.pack(side="left",padx=6)
        self._label(filt,"Table").pack(side="left")
        self.filter_tb_box=self.ttk.Combobox(filt,textvariable=self.filter_table,values=("All",),state="readonly",width=8);self.filter_tb_box.pack(side="left",padx=6)
        se=self.ttk.Entry(filt,textvariable=self.filter_text);se.pack(side="left",padx=6,fill="x",expand=True)
        self._btn(filt,"Filter",self._filter)
        self._btn(filt,"Clear",self._clear_filter)
        fp.bind("<<ComboboxSelected>>",lambda _:self._action(self._filter));self.filter_tb_box.bind("<<ComboboxSelected>>",lambda _:self._action(self._filter));se.bind("<Return>",lambda _:self._action(self._filter))
        self.filter_summary=self.tk.StringVar(value="No review loaded.")
        self.ttk.Label(b,textvariable=self.filter_summary).pack(anchor="w")
        self.find_tree=self._tree(b,("p","t","row","item","action"),("Review order","Table","Position","Review item","Next action"),(90,65,85,300,470),10)
        self.rule_result_tree=self._tree(c,("n","t","k","cond","pass","fail","unknown","na"),("Rule","Table","Type","Conditional","Pass","Fail","Unknown","Not applicable"),(65,65,150,110,80,80,80,110),5)
        self.rule_position_summary=self.tk.StringVar(value="No explicit-rule review loaded.")
        self.ttk.Label(c,textvariable=self.rule_position_summary,wraplength=1000).pack(anchor="w")
        self.rule_find_tree=self._tree(c,("t","pos","rule","state","reason"),("Table","Position","Rule","State","Reason code"),(80,110,85,120,330),5)
        self._label(c,"Conditions are explicit same-row equality only; unknown is not a pass. No skip-logic certification.",wraplength=1000).pack(anchor="w")
        self.full_text=self._readonly_text(d)
        self._label(e,"Aggregate-only preview omits raw identifiers, positions, local labels, paths and hashes. Counts still sensitive; authorize sharing independently.",wraplength=1000).pack(anchor="w",pady=4)
        self.aggregate_text=self._readonly_text(e)
    def _readonly_text(self,parent):
        f=self.ttk.Frame(parent);f.pack(expand=True,fill="both")
        f.rowconfigure(0,weight=1);f.columnconfigure(0,weight=1)
        t=self.tk.Text(f,wrap="word",font=("TkDefaultFont",10),bg="white",fg="#17333e",state="disabled",padx=10,pady=10)
        scroll=self.ttk.Scrollbar(f,orient="vertical",command=t.yview);t.configure(yscrollcommand=scroll.set)
        t.grid(row=0,column=0,sticky="nsew");scroll.grid(row=0,column=1,sticky="ns")
        return t
    @staticmethod
    def _set_text(widget,value):
        widget.configure(state="normal");widget.delete("1.0","end");widget.insert("1.0",value);widget.configure(state="disabled")
    def _run_review(self):
        map_ok=self.map_confirm.get();rules_ok=self.rule_confirm.get()
        self._invalidate_visual()
        def job():
            self.session.confirm(map_ok,rules_ok)
            return self.session.run_review()
        self._worker(job,self._review_done,"Running actual offline review on confirmed source bytes…")
    def _worker(self,fn,done,message):
        self.busy=True;self._status(message)
        def work():
            try:self.jobs.put((True,fn()))
            except GuiError as e:self.jobs.put((False,e.code))
            except Exception:self.jobs.put((False,"input_or_output_failed"))
        threading.Thread(target=work,daemon=True).start()
        def poll():
            try:ok,value=self.jobs.get_nowait()
            except queue.Empty:self.root.after(80,poll);return
            self.busy=False
            if ok:
                try:done(value)
                except GuiError as e:self._error(e.code)
                except Exception:self._error("input_or_output_failed")
            else:self._error(value)
        self.root.after(80,poll)
    def _review_done(self,r):
        self.results=r
        count=r.p1+r.p2
        disposition="REVIEW REQUIRED" if count else "NO FLAGGED RELATIONSHIP FINDINGS IN MAPPED INPUT"
        rules=f"Explicit rule fail/unknown: {r.rule_occurrences}" if r.rules_applied else "No explicit value rules"
        self.review_summary.set(f"{disposition} | Coverage UNKNOWN | Root rows {r.root_rows}; repeat rows {r.repeat_rows}; P1 {r.p1}; P2 {r.p2} | {rules}"+(f" | Recheck: {r.comparison_disposition}" if r.comparison_disposition else ""))
        self._fill(self.rel_tree,[(f"{e.parent} → {e.child}",e.connected,e.directly_linked,e.direct_problems,e.unresolved,e.no_direct_child,
                                  "Not supplied" if e.counts is None else " / ".join(map(str,e.counts))) for e in r.relationships])
        self.filter_tb_box.configure(values=("All",)+tuple(str(i) for i in sorted({f.table for f in r.finding_rows})))
        self._clear_filter()
        self._fill(self.rule_result_tree,[(x.ordinal,x.table,x.kind,"yes" if x.conditional else "no",x.passed,x.failed,x.unknown,x.not_applicable) for x in r.rule_counts])
        self._fill(self.rule_find_tree,[(x.table,x.position,x.rule,x.state,x.reason) for x in r.rule_finding_rows[:200]])
        self.rule_position_summary.set(f"Showing up to 200 retained positions of {r.rule_occurrences} failed/unknown occurrences; {r.rule_omitted} not retained due to bound." if r.rules_applied else "No explicit value rules applied.")
        self._set_text(self.full_text,r.full_report);self._set_text(self.aggregate_text,r.aggregate)
        self.save_full.configure(state="normal");self.save_aggregate.configure(state="normal")
        self._status("Actual local review completed. Nothing saved or shared. Inspect results and choose a new private report filename.")
    def _clear_filter(self):
        self.filter_priority.set("All");self.filter_table.set("All");self.filter_text.set("");self._filter()
    def _filter(self):
        if self.results is None:return
        p=None if self.filter_priority.get()=="All" else int(self.filter_priority.get()[1:])
        t=None if self.filter_table.get()=="All" else int(self.filter_table.get())
        items=self.results.filtered(p,t,self.filter_text.get())
        self._fill(self.find_tree,[(f"P{x.priority}",x.table,x.position,x.item,x.next_action) for x in items[:200]])
        self.filter_summary.set(f"Showing up to 200 of {len(items)} matching occurrences; {len(self.results.finding_rows)} total. Positions use {self.results.unit}.")
    def _save_result(self,aggregate):
        if not self.mb.askyesno("Private local output","Counts"+("" if aggregate else " and positions")+" can still be sensitive. Save only to an authorized private folder? Nothing will be shared.",parent=self.root):return
        path=self.fd.asksaveasfilename(parent=self.root,title="Choose a new local report filename",defaultextension=".md",filetypes=[("Markdown","*.md"),("Text","*.txt")])
        if path:
            self.session.save_report(path,aggregate)
            self._status("New local report written. Coverage remains unknown. Nothing shared.")
    def _close(self):
        if self.busy and not self.mb.askyesno("Review underway","Exit this read-only review without saving a result?",parent=self.root):return
        self.root.destroy()

if __name__=="__main__":
    raise SystemExit(main())
