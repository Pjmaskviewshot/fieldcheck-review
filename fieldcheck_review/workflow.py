"""Opt-in localized relationship workflow; no record identity linkage across exports."""
from collections import Counter
from . import report

PRIORITY={
    'blank_key':1,'duplicate_key':1,'blank_link':1,'orphan':1,'ambiguous':1,
    'upstream_parent_unresolved':2,'count_rule_not_evaluable':2,'expected_count_mismatch':2,
}
UNKNOWN='unknown_even_when_all_mapped_links_and_rules_match'

def summarize(receipt):
    report.render(receipt)
    if receipt.get('repeat_coverage')!=UNKNOWN:
        raise ValueError('unsupported scope')
    pos,unit,extra,_=report.SCHEMAS[receipt['schema']]
    counts=Counter()
    rows=[]
    seen=set()
    edge_map={e['child_table']:e['parent_table'] for e in receipt['edges']}
    for f in receipt['findings']:
        t,n,k=report.nat(f['table']),report.nat(f[pos]),f['kind']
        child=f.get('child_table')
        if t>=len(receipt['tables']) or n<2 or k not in PRIORITY:
            raise ValueError('invalid finding')
        if child is not None:
            if k not in ('count_rule_not_evaluable','expected_count_mismatch') or edge_map.get(report.nat(child))!=t:
                raise ValueError('invalid finding')
        elif k in ('count_rule_not_evaluable','expected_count_mismatch'):
            # Old receipts could lack the edge; fail closed in the new workflow.
            raise ValueError('missing count finding edge')
        key=(t,n,k,child)
        if key in seen: raise ValueError('duplicate finding')
        seen.add(key)
        counts[k]+=1
        rows.append((PRIORITY[k],t,n,k,child))
    rows.sort(key=lambda v:(v[0],v[1],v[2],v[3],-1 if v[4] is None else v[4]))
    return dict(counts=counts,rows=rows,unit=unit,extra=receipt[extra],
        row_counts=[t['records'] for t in receipt['tables']],
        edges=[(e['parent_table'],e['child_table'],e['count_rule'] is not None) for e in receipt['edges']],
        priority1=sum(v[0]==1 for v in rows),priority2=sum(v[0]==2 for v in rows))
    
def comparison(before,after):
    b,a=summarize(before),summarize(after)
    if before['schema']!=after['schema'] or b['edges']!=a['edges'] or len(b['row_counts'])!=len(a['row_counts']):
        raise ValueError('incompatible scope')
    lines=['## Recheck comparison','',
           'Both analyses used the same supplied mapping. Matching structure is not proof of identical export filters, membership or form version.',
           'Compare aggregate findings only; positions may have moved and individual corrections are not verified. No record identifiers are compared or disclosed.',
           '', '| Metric | Prior export | Current export | Change |','|---|---:|---:|---:|']
    def row(label,old,new): return f'| {label} | {old} | {new} | {new-old:+d} |'
    for i,(old,new) in enumerate(zip(b['row_counts'],a['row_counts'])): lines.append(row(f'Table {i} rows',old,new))
    lines.append(row('Unmapped inputs',b['extra'],a['extra']))
    for k in sorted(PRIORITY): lines.append(row(report.KINDS[k],b['counts'][k],a['counts'][k]))
    lines.append(row('Finding occurrences',len(b['rows']),len(a['rows'])))
    if b['row_counts']!=a['row_counts'] or b['extra']!=a['extra']:
        verdict='SCOPE CHANGE POSSIBLE — do not label a reduction as correction; investigate changed counts/filter settings.'
    elif before['input_sha256']==after['input_sha256']:
        verdict='IDENTICAL INPUT BYTES — no independent recheck evidence.'
    else:
        verdict='SCOPE UNCONFIRMED — aggregate changes only; matching row counts do not establish matching records.'
    return lines+['',f'**Recheck disposition: {verdict}**','Coverage remains UNKNOWN. No individual finding is marked resolved automatically.','']

def render(receipt,before=None):
    a=summarize(receipt)
    n=len(a['rows'])
    status='REVIEW REQUIRED' if n else 'NO FLAGGED FINDINGS IN MAPPED INPUT'
    out=['# FieldCheck | Repeat integrity review','',
         f'**Disposition:** {status}  ',
         '**Coverage:** UNKNOWN — no fieldwork or data certification.  ',
         '**Decision:** Data steward review before analysis; no automated corrections.',
         '', '## Executive summary','',
         '| Measure | Result |','|---|---:|',
         f'| Mapped tables | {len(a["row_counts"])} |',
         f'| Root rows | {a["row_counts"][0]} |',
         f'| Repeat rows across mapped tables | {sum(a["row_counts"][1:])} |',
         f'| Finding occurrences | {n} |',
         f'| P1 — identifier and direct link checks | {a["priority1"]} |',
         f'| P2 — ancestry and declared count follow-up | {a["priority2"]} |',
         '', 'Finding occurrences can overlap on a row; these are not unique people or incidents.',
         'A parent without repeat rows can be legitimate; check an explicitly collected expected count and export scope before inferring a problem.',
         '', '## Triage queue','',
         'P1 reviews foundational identifiers/direct links before interpreting dependent P2 findings. Priorities indicate review order, not severity or culpability.']
    if n:
        out+=['','| Priority | Table | '+a['unit']+' | Review item | Next action |','|---|---:|---:|---|---|']
        for p,t,r,k,c in a['rows'][:200]:
            item=report.KINDS[k]+(f' (repeat table {c})' if c is not None else '')
            out.append(f'| P{p} | {t} | {r} | {item} | {report.ACTIONS[k]} |')
        if n>200:out+=['',f'Showing first 200 of {n} sorted occurrences. Remaining findings require local detailed receipt review.']
    else: out+=['','No flagged findings in the selected tables. This is not a full-data pass.']
    out+=['','## Correction and recheck checklist','',
          '- [ ] Confirm mapping and export filters/version with the authorized data steward.',
          '- [ ] Locate flagged rows in the original export using local table mapping and row positions.',
          '- [ ] Verify genuine source corrections with the data steward; do not edit the report or delete rows automatically.',
          '- [ ] Re-export under deliberately equivalent settings; run the same mapping and compare aggregate results.',
          '- [ ] Review any new, remaining or apparently reduced findings; scope and individual resolutions still require human evidence.',
          '', 'Keep source files and mapping private. Counts and positions can still be sensitive. No raw IDs or input hashes are printed here.','']
    if before is not None: out+=comparison(before,receipt)
    out+=['## Technical relationship detail','',report.render(receipt)]
    return '\n'.join(out)
