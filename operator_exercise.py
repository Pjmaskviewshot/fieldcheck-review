"""Simulated operator exercise; no actual user study or performance claim."""
from pathlib import Path
import hashlib
import json
import subprocess
import sys
import tempfile
import time

ROOT=Path(__file__).resolve().parent
# Independently traced by hand from the fictional example rows; no adapter imports.
EXPECTED={
 "workbook": {
  "source":"fictional-nested.xlsx","mapping":"workbook-mapping.json",
  "rows":[3,4,5],
  "edges":[[3,3,1,0,1],[4,3,1,1,1]],
  "rules":[[3,0,0],[3,0,1]],
  "findings":[[1,5,"count_rule_not_evaluable",2],[1,5,"orphan",None],
              [2,5,"upstream_parent_unresolved",None],[2,6,"orphan",None]],
 },
 "odk-zip": {
  "source":"fictional-odk-shaped.zip","mapping":"odk-zip-mapping.json",
  "rows":[2,2,2],"edges":[[1,1,1,0,1],[2,1,0,1,0]],
  "rules":[None,None],
  "findings":[[1,3,"orphan",None],[2,3,"upstream_parent_unresolved",None]],
 },
}

def summarize(d):
    return {
        "rows":[t["records"] for t in d["tables"]],
        "edges":[[e["direct_link_counts"]["linked"],e["linked_and_root_connected"],
                  e["direct_link_counts"]["orphan"],e["linked_but_upstream_unresolved"],
                  e["parents_without_direct_linked_child"]] for e in d["edges"]],
        "rules":[[v["matched"],v["mismatched"],v["not_evaluable"]] if (v:=e["count_rule"]) is not None else None for e in d["edges"]],
        "findings":[[f["table"],f.get("worksheet_row",f.get("csv_record")),f["kind"],f.get("child_table")] for f in d["findings"]],
    }

def main():
    outcomes=[]
    with tempfile.TemporaryDirectory() as tmp:
        for fmt,expected in EXPECTED.items():
            src=ROOT/"examples"/expected["source"]
            mp=ROOT/"examples"/expected["mapping"]
            initial=(hashlib.sha256(src.read_bytes()).hexdigest(),hashlib.sha256(mp.read_bytes()).hexdigest())
            args=[sys.executable,"-m","fieldcheck_review",str(src),"--format",fmt,"--mapping",str(mp)]
            p=Path(tmp)/(fmt+".json")
            tick=time.perf_counter()
            subprocess.run(args+["--output",str(p),"--detail-json"],cwd=ROOT,check=True,capture_output=True,timeout=20)
            json_seconds=time.perf_counter()-tick
            found=summarize(json.loads(p.read_text(encoding="utf-8")))
            truth={k:expected[k] for k in found}
            assert found==truth,(fmt,found,truth)
            md=Path(tmp)/(fmt+".md")
            tick=time.perf_counter()
            subprocess.run(args+["--output",str(md)],cwd=ROOT,check=True,capture_output=True,timeout=20)
            md_seconds=time.perf_counter()-tick
            review=md.read_text(encoding="utf-8")
            assert "coverage" in review and "This alone is not an error" in review
            assert review==(ROOT/"examples"/(fmt+"-review.md" if fmt=="odk-zip" else "workbook-review.md")).read_text(encoding="utf-8")
            later=(hashlib.sha256(src.read_bytes()).hexdigest(),hashlib.sha256(mp.read_bytes()).hexdigest())
            assert initial==later
            outcomes.append({"input":fmt,"manual_trace_agrees":True,"expected":truth,
                    "source_and_mapping_unchanged":True,"json_machine_seconds":round(json_seconds,4),
                    "markdown_machine_seconds":round(md_seconds,4)})
    print(json.dumps({"method":"hand-traced known fictional example; one local subprocess per output",
             "limitations":"No human usability timing, actual Central export, independent customer or demand evidence. No causal productivity claim.",
             "results":outcomes},indent=2))

if __name__=="__main__":
    main()
