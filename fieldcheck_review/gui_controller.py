"""Private local native-UI controller for the FieldCheck 0.4 candidate.

Headless testable, deliberately no tkinter imports here. All data review is
delegated to the existing adapters and report/workflow/rule implementations.
No outgoing requests or telemetry. Actual authorized sources/mappings remain local.
"""
from __future__ import annotations
import copy
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from . import workbook, odk_zip, workflow, report, value_rules
from .__main__ import write_new, MAX_MAP

FORMATS = ("workbook", "odk-zip")

class GuiError(Exception):
    """Constant, privacy-minimized error code. Never embed paths or cell values."""
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code

def _fail(code):
    raise GuiError(code)

def _constant_error(exc):
    import re
    code = str(exc)
    if isinstance(exc,(workbook.InputError,value_rules.RuleError,GuiError)) and re.fullmatch(r"[a-z][a-z0-9_]{0,80}",code):
        return GuiError(code)
    return GuiError("input_or_output_failed")

def _unique_keys(pairs):
    d = {}
    for k,v in pairs:
        if k in d:
            raise ValueError("duplicate")
        d[k]=v
    return d

def load_config(path: Path, kind: str):
    if kind not in ("mapping","rule"):
        _fail("invalid_configuration_kind")
    try:
        with Path(path).open("rb") as f:
            data=f.read(MAX_MAP+1)
        if len(data)>MAX_MAP:
            _fail("mapping_too_large" if kind=="mapping" else "rule_config_too_large")
        ans=json.loads(data,object_pairs_hook=_unique_keys)
        if not isinstance(ans,dict):
            _fail("invalid_mapping" if kind=="mapping" else "invalid_rule_config")
        return ans
    except GuiError:
        raise
    except Exception:
        _fail("invalid_mapping" if kind=="mapping" else "invalid_rule_config")

def validate_mapping(mapping: dict, fmt: str):
    """Reuse existing exact explicit mapping contract; no inferred edges."""
    if fmt not in FORMATS:
        _fail("invalid_format")
    try:
        m=copy.deepcopy(mapping)
        if fmt=="odk-zip":
            if not isinstance(m,dict) or set(m)!={"tables"} or not isinstance(m["tables"],list):
                _fail("invalid_mapping")
            rows=[]
            for item in m["tables"]:
                if not isinstance(item,dict) or "member" not in item or "sheet" in item:
                    _fail("invalid_mapping")
                spec=dict(item);spec["sheet"]=spec.pop("member")
                if not isinstance(spec["sheet"],str) or not spec["sheet"].lower().endswith(".csv"):
                    _fail("mapped_member_must_be_csv")
                rows.append(spec)
            workbook._mapping({"tables":rows})
        else:
            workbook._mapping(m)
        if len(json.dumps(m,ensure_ascii=False).encode("utf-8"))>MAX_MAP:
            _fail("mapping_too_large")
        return m
    except GuiError:
        raise
    except Exception as exc:
        raise _constant_error(exc) from None

def validate_rules(config: dict|None, table_count: int):
    if config is None:
        return None
    try:
        ans=copy.deepcopy(config)
        value_rules.compile_rules(ans,table_count)
        if len(json.dumps(ans,ensure_ascii=False).encode("utf-8"))>MAX_MAP:
            _fail("rule_config_too_large")
        return ans
    except GuiError:
        raise
    except Exception as exc:
        raise _constant_error(exc) from None

def make_rule(table: int,column: str,kind: str,*,allowed_values: list[str]|None=None,
              minimum: str="",maximum: str="",when_column: str="",when_equals: str=""):
    """No-code editor translates explicit fields into the existing declarative schema."""
    r={"table":table,"column":column,"type":kind}
    if kind=="allowed":
        r["values"]=allowed_values if allowed_values is not None else []
    elif kind=="numeric_range":
        r.update(min=minimum,max=maximum)
    if when_column or when_equals:
        r["when"]={"column":when_column,"equals":when_equals}
    if type(table) is not int or table<0:
        _fail("invalid_rule_config")
    validate_rules({"version":1,"rules":[r]},table+1)
    return r

def _fingerprint(path: Path):
    """Bounded hash at confirmation; do not retain raw bytes or expose digest."""
    try:
        with path.open("rb") as f:
            data=f.read(workbook.MAX_BYTES+1)
        if len(data)>workbook.MAX_BYTES:
            _fail("source_too_large")
        return hashlib.sha256(data).hexdigest()
    except GuiError:
        raise
    except Exception:
        _fail("source_read_failed")

def schema_available():
    try:
        from .schema import inspect_schema
        return callable(inspect_schema)
    except ImportError:
        return False

def inspect_local_schema(path: Path, fmt: str):
    """Optional independent schema lane. Never infer relationships or counts."""
    if fmt not in FORMATS:
        _fail("invalid_format")
    try:
        from .schema import inspect_schema
    except ImportError:
        _fail("schema_helper_unavailable")
    try:
        s=inspect_schema(Path(path),fmt)
        if not isinstance(s,dict) or s.get("schema")!="fieldcheck-local-schema/1" or s.get("format")!=fmt or s.get("relationship_confirmation_required") is not True:
            _fail("schema_helper_invalid_response")
        return s
    except GuiError:
        raise
    except Exception as exc:
        raise _constant_error(exc) from None

@dataclass(frozen=True)
class Finding:
    priority: int
    table: int
    position: int
    item: str
    next_action: str

@dataclass(frozen=True)
class RuleFinding:
    table: int
    position: int
    rule: int
    state: str
    reason: str

@dataclass(frozen=True)
class RuleCount:
    ordinal: int
    table: int
    kind: str
    conditional: bool
    passed: int
    failed: int
    unknown: int
    not_applicable: int

@dataclass(frozen=True)
class Relation:
    parent: int
    child: int
    connected: int
    directly_linked: int
    direct_problems: int
    unresolved: int
    no_direct_child: int
    # None indicates explicitly no declared count supplied.
    counts: tuple[int,int,int]|None

@dataclass(frozen=True)
class Result:
    # All fields are sanitized report output, not raw receipt/mapping/rule values.
    full_report: str
    aggregate: str
    unit: str
    root_rows: int
    repeat_rows: int
    p1: int
    p2: int
    finding_rows: tuple[Finding,...]
    relationships: tuple[Relation,...]
    rule_counts: tuple[RuleCount,...]
    rule_finding_rows: tuple[RuleFinding,...]
    rule_occurrences: int
    rule_omitted: int
    rules_applied: bool
    comparison_disposition: str|None
    def filtered(self,priority=None,table=None,query=""):
        q=query.casefold().strip()
        return tuple(f for f in self.finding_rows
                    if (priority is None or f.priority==priority)
                    and (table is None or f.table==table)
                    and (not q or q in (f.item+" "+f.next_action).casefold()))

@dataclass(frozen=True)
class _Request:
    source: Path
    fmt: str
    mapping: dict
    rules: dict|None
    before: Path|None
    # Internal source digest guards confirmed bytes, never rendered.
    digest: str
    before_digest: str|None

def _format_result(receipt,before=None):
    """Exactly reuse published renderer and preserve CLI content parity."""
    report.render(receipt)
    formatted=workflow.render(receipt,before)
    vr=receipt.get("value_rules")
    if vr is not None:
        label="VALUE RULE REVIEW REQUIRED" if vr["finding_occurrences"] else "NO FAILED OR UNKNOWN EXPLICIT RULE OUTCOMES"
        formatted="**Explicit value-rule disposition: "+label+". Relationship findings and scope are separate.**\n\n"+formatted
        formatted+="\n"+value_rules.render(vr,"Worksheet row" if receipt["schema"]=="fieldcheck-native-workbook/0.2-LAB" else "CSV logical record")
    s=workflow.summarize(receipt)
    findings=tuple(Finding(p,t,n,report.KINDS[k]+(f" (repeat table {c})" if c is not None else ""),report.ACTIONS[k])
                   for p,t,n,k,c in s["rows"])
    relationships=tuple(Relation(e["parent_table"],e["child_table"],e["linked_and_root_connected"],
          e["direct_link_counts"]["linked"],sum(e["direct_link_counts"][k] for k in ("blank_link","orphan","ambiguous")),
          e["linked_but_upstream_unresolved"],e["parents_without_direct_linked_child"],
          None if e["count_rule"] is None else tuple(e["count_rule"][k] for k in ("matched","mismatched","not_evaluable")))
          for e in receipt["edges"])
    rulecounts=()
    rulefinds=()
    if vr is not None:
        rulecounts=tuple(RuleCount(r["rule"],r["table"],r["type"],r["conditional"],
                         *(r["counts"][k] for k in ("pass","fail","unknown","not_applicable"))) for r in vr["rules"])
        # Codes are finite constants produced by engine and are not raw values.
        rulefinds=tuple(RuleFinding(f["table"],f["position"],f["rule"],f["state"],f["reason"]) for f in vr["findings"])
    verdict=None if before is None else next(x.removeprefix("**Recheck disposition: ").removesuffix("**")
                    for x in workflow.comparison(before,receipt) if x.startswith("**Recheck disposition: "))
    agg=["FieldCheck | Aggregate relationship and explicit-rule summary",
         "Coverage: UNKNOWN; no survey completeness, correctness, or anonymization certification.",
         "Disposition: REVIEW REQUIRED" if findings else "Disposition: NO FLAGGED RELATIONSHIP FINDINGS IN MAPPED INPUT",
         f"Root rows: {s['row_counts'][0]}; repeat rows: {sum(s['row_counts'][1:])}",
         f"Finding occurrences: {len(findings)} (not unique people/incidents)",
         f"P1 = {s['priority1']}; P2 = {s['priority2']}. Review order, not severity.",
         f"Unmapped inputs: {s['extra']} (not certified empty)."]
    for k in sorted(s["counts"]):
        agg.append(f"{report.KINDS[k]}: {s['counts'][k]}")
    for e in relationships:
        agg.append(f"Table {e.parent} → {e.child}: {e.connected} root connected; {e.directly_linked} direct; {e.direct_problems} direct problems; {e.unresolved} unresolved ancestry.")
    if vr is None:
        agg.append("Explicit value rules: not supplied; no value-rule conclusions.")
    else:
        agg.append(f"Explicit rule failed/unknown occurrences: {vr['finding_occurrences']}; distinct from relationship findings.")
        sc={state:sum(r["counts"][state] for r in vr["rules"]) for state in ("pass","fail","unknown","not_applicable")}
        agg.append("Rule outcomes: "+", ".join(f"{k} {v}" for k,v in sc.items())+". Unknown is not pass; no XLSForm relevance inference.")
    if verdict:
        agg.append("Recheck: "+verdict)
        b=workflow.summarize(before)
        agg.append(f"Relationship findings: prior {len(b['rows'])}; current {len(findings)}; change {len(findings)-len(b['rows']):+d}.")
        agg.append("Aggregate only; no individual corrections verified.")
    agg.append("Counts can still be sensitive. No row positions, raw identifiers, source labels, paths, hashes or rule literals in this aggregate preview. Obtain authorization before sharing.")
    return Result(formatted,"\n".join(agg)+"\n",s["unit"],s["row_counts"][0],sum(s["row_counts"][1:]),
                  s["priority1"],s["priority2"],findings,relationships,rulecounts,rulefinds,
                  0 if vr is None else vr["finding_occurrences"],0 if vr is None else vr["omitted_findings"],vr is not None,verdict)

class Session:
    """Explicit choice and confirmation. Changes invalidate old result/request."""
    def __init__(self):
        self.source=None;self.fmt=None;self.before=None
        self.mapping=None;self.rules=None;self.rules_chosen=False
        self._confirmed=None;self.result=None
        self._protected=set()
    def _invalidate(self):
        self._confirmed=None;self.result=None
    def set_source(self,path,fmt):
        if fmt not in FORMATS:
            _fail("invalid_format")
        p=Path(path)
        if self.fmt!=fmt:
            self.mapping=None;self.rules=None;self.rules_chosen=False
        self.source=p;self.fmt=fmt;self._protected.add(p)
        self._invalidate()
    def set_prior(self,path=None):
        self.before=None if not path else Path(path)
        if self.before is not None:self._protected.add(self.before)
        self._invalidate()
    def set_mapping(self,mapping,path=None):
        if self.fmt not in FORMATS:
            _fail("invalid_format")
        m=validate_mapping(mapping,self.fmt)
        # If ordinals or fields change, do not silently retarget rules.
        if m!=self.mapping:
            self.rules=None;self.rules_chosen=False
        self.mapping=m
        if path is not None:self._protected.add(Path(path))
        self._invalidate()
    def import_mapping(self,path):
        self.set_mapping(load_config(Path(path),"mapping"),path)
    def set_rules(self,rules,path=None):
        if self.mapping is None:
            _fail("mapping_required")
        self.rules=validate_rules(rules,len(self.mapping["tables"]))
        self.rules_chosen=True
        if path is not None:self._protected.add(Path(path))
        self._invalidate()
    def import_rules(self,path):
        self.set_rules(load_config(Path(path),"rule"),path)
    def confirm(self,mapping_ok:bool,rules_ok:bool):
        self._invalidate()
        if mapping_ok is not True or rules_ok is not True:
            _fail("explicit_confirmation_required")
        if self.source is None or self.mapping is None or not self.rules_chosen or self.fmt not in FORMATS:
            _fail("configuration_incomplete")
        if self.rules is not None and self.before is not None:
            _fail("incompatible_report_options")
        m=validate_mapping(self.mapping,self.fmt)
        r=validate_rules(self.rules,len(m["tables"]))
        d=_fingerprint(self.source)
        bd=None if self.before is None else _fingerprint(self.before)
        self._confirmed=_Request(self.source,self.fmt,m,r,self.before,d,bd)
    @property
    def confirmed(self):return self._confirmed is not None
    def run_review(self):
        self.result=None
        request=self._confirmed
        if request is None:
            _fail("explicit_confirmation_required")
        try:
            # Hash check before engine read and compare receipt of exact bytes.
            if _fingerprint(request.source)!=request.digest or (request.before is not None and _fingerprint(request.before)!=request.before_digest):
                _fail("confirmed_source_changed")
            adapter=workbook if request.fmt=="workbook" else odk_zip
            receipt=adapter.receipt(request.source,copy.deepcopy(request.mapping),copy.deepcopy(request.rules))
            if receipt.get("input_sha256")!=request.digest:
                _fail("confirmed_source_changed")
            before=None
            if request.before is not None:
                before=adapter.receipt(request.before,copy.deepcopy(request.mapping))
                if before.get("input_sha256")!=request.before_digest:
                    _fail("confirmed_source_changed")
            ans=_format_result(receipt,before)
            # Do not publish a stale result if session was changed concurrently.
            if self._confirmed is not request:
                _fail("configuration_changed")
            self.result=ans
            return ans
        except GuiError as e:
            if e.code in ("confirmed_source_changed","configuration_changed"):self._invalidate()
            raise
        except Exception as exc:
            raise _constant_error(exc) from None
    def save_report(self,path,aggregate=False):
        if self.result is None:
            _fail("review_required")
        try:
            p=Path(path)
            if p.exists() or p.is_symlink() or p.resolve() in {v.resolve() for v in self._protected}:
                _fail("output_must_be_new")
            if p.suffix.lower() not in (".md",".txt"):
                _fail("report_extension_required")
            # Existing engine's private staged and atomic no-clobber writer.
            write_new(p,self.result.aggregate if aggregate else self.result.full_report)
        except GuiError:
            raise
        except FileExistsError:
            _fail("output_must_be_new")
        except Exception as exc:
            raise _constant_error(exc) from None
