"""Explicit bounded data-quality rules over mapped table records; no expressions."""
from collections import Counter
from decimal import Decimal, InvalidOperation
import math
import re

MAX_RULES=64
MAX_PER_TABLE=16
MAX_VALUE=1024
MAX_EVALUATIONS=500_000
MAX_DISPLAY=200
MAX_FINDINGS=10_000
UNKNOWN=object()
DECIMAL=re.compile(r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)\Z',re.ASCII)
KINDS={'required','allowed','numeric_range','unique'}
STATES=('pass','fail','unknown','not_applicable')

class RuleError(ValueError):pass

def fail(code='invalid_rule_config'):raise RuleError(code)

def text(value):
    if not isinstance(value,str):return UNKNOWN
    value=value.strip()
    return (value or None) if len(value)<=MAX_VALUE else UNKNOWN

def cell_value(cell):
    if cell is None or cell.value is None:return None
    if cell.data_type in ('f','e') or isinstance(cell.value,bool):return UNKNOWN
    v=cell.value
    if isinstance(v,str):return text(v)
    if isinstance(v,int) and abs(v)<=2**53-1:return str(v)
    if isinstance(v,float) and math.isfinite(v) and abs(v)<=2**53-1:
        return format(Decimal(str(v)).normalize(),'f')
    return UNKNOWN

def decimal(v):
    if not isinstance(v,str) or len(v)>64 or not DECIMAL.fullmatch(v):return None
    try:return Decimal(v)
    except InvalidOperation:return None

def literal(v):
    if not isinstance(v,str) or text(v)!=v or not v:fail()
    return v

def column(v):
    if not isinstance(v,str) or not 1<=len(v)<=256 or not v.strip():fail()
    return v

def compile_rules(config,table_count):
    if not isinstance(config,dict) or set(config)!={'version','rules'} or type(config['version']) is not int or config['version']!=1:fail()
    rows=config['rules']
    if not isinstance(rows,list) or not 1<=len(rows)<=MAX_RULES:fail()
    out=[];per=Counter()
    for i,r in enumerate(rows):
        if not isinstance(r,dict) or not isinstance(r.get('type'),str) or r['type'] not in KINDS:fail()
        k=r['type']; required={'table','column','type'}
        extra={'allowed':{'values'},'numeric_range':{'min','max'}}.get(k,set())
        if not (required|extra)<=set(r)<=(required|extra|{'when'}):fail()
        t=r['table']
        if type(t) is not int or not 0<=t<table_count:fail()
        per[t]+=1
        if per[t]>MAX_PER_TABLE:fail()
        q={'index':i,'table':t,'column':column(r['column']),'type':k}
        if k=='allowed':
            v=r['values']
            if not isinstance(v,list) or not 1<=len(v)<=32:fail()
            a=[literal(s) for s in v]
            if len(set(a))!=len(a):fail()
            q['values']=frozenset(a)
        if k=='numeric_range':
            lo=decimal(literal(r['min']));hi=decimal(literal(r['max']))
            if lo is None or hi is None or lo>hi:fail()
            q.update(lo=lo,hi=hi)
        if 'when' in r:
            w=r['when']
            if not isinstance(w,dict) or set(w)!={'column','equals'}:fail()
            q['when']=(column(w['column']),literal(w['equals']))
        out.append(q)
    return out

class RuleEngine:
    def __init__(self,config,table_count):
        self.rules=compile_rules(config,table_count)
        self.by=[[] for _ in range(table_count)]
        for r in self.rules:self.by[r['table']].append(r)
        self.counts=[Counter(dict.fromkeys(STATES,0)) for _ in self.rules]
        self.seen=[{} for _ in self.rules]
        self.findings=[]
        self.findings_total=0
        self.evaluations=0
        self.finished=False
    def fields(self,t):
        return {f for r in self.by[t] for f in ([r['column']]+([r['when'][0]] if 'when' in r else []))}
    def record(self,r,pos,state,code=None):
        self.counts[r['index']][state]+=1
        if state in ('fail','unknown'):
            self.findings_total+=1
            if len(self.findings)<MAX_FINDINGS:
                self.findings.append({'table':r['table'],'position':pos,'rule':r['index'],'state':state,'reason':code})
    def feed(self,t,pos,get):
        if self.finished:fail('invalid_rule_state')
        for r in self.by[t]:
            self.evaluations+=1
            if self.evaluations>MAX_EVALUATIONS:fail('rule_evaluation_limit')
            if 'when' in r:
                col,expected=r['when'];cond=get(col)
                if cond is None or cond is UNKNOWN:
                    self.record(r,pos,'unknown','applicability_unknown');continue
                if cond!=expected:
                    self.record(r,pos,'not_applicable');continue
            v=get(r['column']);k=r['type']
            if v is UNKNOWN:
                self.record(r,pos,'unknown','unsupported_value');continue
            if v is None:
                self.record(r,pos,'fail' if k=='required' else 'unknown','required_missing' if k=='required' else 'blank_value');continue
            if k=='required':self.record(r,pos,'pass')
            elif k=='allowed':self.record(r,pos,'pass' if v in r['values'] else 'fail','value_not_allowed')
            elif k=='numeric_range':
                n=decimal(v)
                if n is None:self.record(r,pos,'fail','not_numeric')
                else:self.record(r,pos,'pass' if r['lo']<=n<=r['hi'] else 'fail','outside_range')
            elif k=='unique':
                seen=self.seen[r['index']]
                if v in seen:
                    old=seen[v]
                    if old is not None:
                        self.counts[r['index']]['pass']-=1
                        self.record(r,old,'fail','duplicate_value')
                        seen[v]=None
                    self.record(r,pos,'fail','duplicate_value')
                else:
                    seen[v]=pos;self.record(r,pos,'pass')
    def finish(self):
        if self.finished:fail('invalid_rule_state')
        self.finished=True
        for seen in self.seen:seen.clear()
        return {'schema':'fieldcheck-value-rules/1','rules':[{'rule':r['index'],'table':r['table'],'type':r['type'],'conditional':'when' in r,'counts':dict(self.counts[r['index']])} for r in self.rules],
            'finding_occurrences':self.findings_total,'findings':sorted(self.findings,key=lambda f:(f['table'],f['position'],f['rule'],f['state'])),
            'omitted_findings':self.findings_total-len(self.findings),
            'scope':'Explicit rules only; applicability and survey completeness cannot be certified.'}

def render(r,unit):
    lines=['## Explicit value-rule review','',
           'Only the local rule file was applied. Unknown is not a pass; not applicable means the configured condition was false. These rules are not XLSForm skip logic or full form validation.',
           '', '| Rule | Table | Check | Conditional | Pass | Fail | Unknown | Not applicable |','|---:|---:|---|---|---:|---:|---:|---:|']
    for v in r['rules']:
        c=v['counts']
        lines.append(f"| {v['rule']} | {v['table']} | {v['type']} | {'yes' if v['conditional'] else 'no'} | {c['pass']} | {c['fail']} | {c['unknown']} | {c['not_applicable']} |")
    lines+=['',f"Finding occurrences (failed or unknown): {r['finding_occurrences']}. Not distinct people.",'']
    if r['finding_occurrences']:
        lines+=['| Table | '+unit+' | Rule | Status | Review reason |','|---:|---:|---:|---|---|']
        reasons={'required_missing':'Required value missing','unsupported_value':'Unsupported or too large value; review locally','blank_value':'Blank value; check applicability/required rule','applicability_unknown':'Condition cannot be evaluated; do not infer skip or missing','value_not_allowed':'Value outside configured choices','not_numeric':'Not a supported plain decimal number','outside_range':'Outside configured numeric limits','duplicate_value':'Same normalized value occurs more than once'}
        for f in r['findings'][:MAX_DISPLAY]:
            lines.append(f"| {f['table']} | {f['position']} | {f['rule']} | {f['state'].upper()} | {reasons[f['reason']]} |")
        if r['finding_occurrences']>MAX_DISPLAY:
            lines+=['',f"Showing up to {MAX_DISPLAY} retained positions; {r['omitted_findings']} occurrences were not retained due to size limit. Use counts and smaller authorized extracts for follow-up."]
    else:lines+=['No failed or unknown outcomes for the explicit rules. This is not a data certification.']
    lines+=['','Rule and table ordinals refer to your private configuration; no column names, input values, identifiers, condition literals or range boundaries are printed. Keep the rule file private.','']
    return '\n'.join(lines)
