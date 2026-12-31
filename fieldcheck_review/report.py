"""Render a plain-text, privacy-minimized FieldCheck review summary from a lab receipt."""
SCHEMAS={'fieldcheck-native-workbook/0.2-LAB':('worksheet_row','worksheet row','unmapped_sheets','worksheets'),
         'fieldcheck-odk-zip/0.1-LAB':('csv_record','CSV logical record','unmapped_members','archive members')}
KINDS={'blank_key':'Missing record identifier','duplicate_key':'Non-unique record identifier',
       'blank_link':'Missing parent identifier','orphan':'Parent absent from supplied tables',
       'ambiguous':'Parent identifier matches multiple records','upstream_parent_unresolved':'Direct parent exists, but ancestry is unresolved',
       'count_rule_not_evaluable':'Declared count cannot be evaluated','expected_count_mismatch':'Declared child count differs from direct links'}
ACTIONS={'blank_key':'Review the source identifier and regenerate the export.',
         'duplicate_key':'Check whether these rows represent duplicate records or export structure.',
         'blank_link':'Inspect the mapped link column in the original record.',
         'orphan':'Check the selected export scope and mapping; do not delete the record automatically.',
         'ambiguous':'Resolve the parent key ambiguity with the data steward.',
         'upstream_parent_unresolved':'Resolve the upstream parent link before treating this row as root-connected.',
         'count_rule_not_evaluable':'Check the declared count, parent identifier and ancestry.',
         'expected_count_mismatch':'Review expected counts and linked rows for this mapped repeat.'}

def nat(v):
    if type(v) is not int or not 0<=v<=100001: raise ValueError('invalid receipt')
    return v

def render(r):
    if not isinstance(r,dict) or r.get('schema') not in SCHEMAS: raise ValueError('invalid receipt')
    pos,unit,extra,extra_label=SCHEMAS[r['schema']]
    tables=r['tables']; edges=r['edges']; fs=r['findings']
    if not isinstance(tables,list) or not 1<=len(tables)<=32 or not isinstance(edges,list) or len(edges)!=len(tables)-1 or not isinstance(fs,list): raise ValueError('invalid receipt')
    counts=[]
    out=['# FieldCheck | Relationship review','', '**Scope: supplied file and explicit mapping only.**',
         'This receipt is a review aid, not a certification of complete survey coverage, correct responses, or anonymization.',
         '', '## 1. Tables', '', '| Mapped table | Rows | Distinct nonblank identifiers |','|---|---:|---:|']
    for i,t in enumerate(tables):
        if nat(t['table'])!=i: raise ValueError('invalid receipt')
        n,k=nat(t['records']),nat(t['distinct_nonblank_keys'])
        if k>n: raise ValueError('invalid receipt')
        counts.append(n); out.append(f'| {i} | {n} | {k} |')
    out += ['',f'Ignored/unmapped {extra_label}: {nat(r[extra])}. They are not certified empty.', '',
            '## 2. Relationships','',
            '| Parent → child | Connected to a unique root | Directly linked | Direct link problems | Linked but ancestry unresolved |',
            '|---|---:|---:|---:|---:|']
    rules=[]; parent_by={}
    for i,e in enumerate(edges,1):
        p,c=nat(e['parent_table']),nat(e['child_table'])
        if c!=i or p>=c: raise ValueError('invalid receipt')
        parent_by[c]=p
        d=e['direct_link_counts']
        if set(d)!={'linked','blank_link','orphan','ambiguous'}: raise ValueError('invalid receipt')
        linked,blank,orphan,amb=[nat(d[k]) for k in ('linked','blank_link','orphan','ambiguous')]
        connected,unresolved=nat(e['linked_and_root_connected']),nat(e['linked_but_upstream_unresolved'])
        if linked+blank+orphan+amb!=counts[c] or connected+unresolved!=linked: raise ValueError('invalid receipt')
        out.append(f'| {p} → {c} | {connected}/{counts[c]} | {linked} | {blank+orphan+amb} ({blank} missing, {orphan} absent, {amb} ambiguous) | {unresolved} |')
        without=nat(e['parents_without_direct_linked_child'])
        rule=e['count_rule']
        if rule is None: result='Not supplied; no child-count completeness conclusion.'
        else:
            if set(rule)!={'matched','mismatched','not_evaluable'}: raise ValueError('invalid receipt')
            values=[nat(rule[k]) for k in ('matched','mismatched','not_evaluable')]
            if sum(values)!=counts[p]: raise ValueError('invalid receipt')
            result=f'{values[0]} matched; {values[1]} mismatched; {values[2]} not evaluable.'
        rules.append(f'- {p} → {c}: {without} uniquely identified parent row(s) have no direct child. This alone is not an error. Count rule: {result}')
    out += ['', '### Declared repeat-count checks','',*(rules or ['No child table was mapped; repeat coverage remains unknown.']), '',
            '## 3. Review queue','']
    if not fs: out.append('No flagged findings in the selected tables. This is not a full-data pass.')
    else:
        out.extend(['| Table | '+unit.capitalize()+' | Review item |','|---|---:|---|'])
        kinds=set()
        # Avoid dumping arbitrary text from a supplied receipt; display bounded ordinal positions only.
        for f in fs[:200]:
            t,n,k=nat(f['table']),nat(f[pos]),f['kind']
            if t>=len(tables) or n<2 or k not in KINDS: raise ValueError('invalid receipt')
            kinds.add(k)
            msg=KINDS[k]
            if 'child_table' in f:
                child=nat(f['child_table'])
                if parent_by.get(child)!=t or k not in ('count_rule_not_evaluable','expected_count_mismatch'): raise ValueError('invalid receipt')
                msg+=f' (repeat table {child})'
            elif k in ('count_rule_not_evaluable','expected_count_mismatch'):
                children=[c for c,p in parent_by.items() if p==t and edges[c-1]['count_rule'] is not None]
                msg+=' (review mapped child tables: '+', '.join(map(str,children))+')'
            out.append(f'| {t} | {n} | {msg} |')
        if len(fs)>200: out.append(f'\nFirst 200 of {len(fs)} findings displayed; consult the local detailed receipt for the rest.')
        out += ['', 'Suggested next steps:', *['- '+ACTIONS[k] for k in sorted(kinds)]]
    out += ['', '## 4. Before sharing','',
            '- This is a relationship check within the supplied scope; export filters, omitted repeats, and fieldwork quality remain unknown.',
            '- Table numbers correspond to the local mapping, not member names. Resolve positions in the original file without changing it.',
            '- Counts and positions may be sensitive. Review the report before sharing; no identifiers, raw paths or hash are printed here.',
            '- Confirm corrected source records with the data steward and regenerate the receipt rather than editing findings.',
            '']
    return '\n'.join(out)

if __name__ == '__main__':
    raise SystemExit("FieldCheck: use python -m fieldcheck_review")
