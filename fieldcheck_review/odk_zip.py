"""Experimental offline receipt for explicitly mapped ODK-shaped CSV archives."""
from __future__ import annotations
import argparse, csv, io, json, hashlib, sys, zipfile
from pathlib import Path

# Share the workbook and ZIP relationship engine inside this standalone package.
from . import value_rules
from .workbook import InputError, _fail, _mapping, _analyze, MAX_BYTES, MAX_ROWS, MAX_COLS, SafeParser, MAX_TOTAL_RECORDS, MAX_TOTAL_CELLS
MAX_MEMBERS = 4096
MAX_MAPPED_BYTES = 32 * 1024 * 1024

def _count(value):
    value=value.strip()
    return int(value) if value.isascii() and value.isdecimal() and len(value)<=8 and int(value)<=MAX_ROWS else None

def receipt(path, mapping, rules=None):
    try:
        # Explicit member mappings only; no name heuristics or extraction.
        if not isinstance(mapping,dict) or set(mapping)!={'tables'} or not isinstance(mapping['tables'],list):
            _fail('invalid_mapping')
        specs=[]
        for obj in mapping['tables']:
            if not isinstance(obj,dict) or 'member' not in obj or 'sheet' in obj:
                _fail('invalid_mapping')
            spec=dict(obj); spec['sheet']=spec.pop('member')
            specs.append(spec)
        specs=_mapping({'tables':specs})
        engine=value_rules.RuleEngine(rules,len(specs)) if rules is not None else None
        for spec in specs:
            if not spec['sheet'].lower().endswith('.csv'):
                _fail('mapped_member_must_be_csv')
        with Path(path).open('rb') as f: raw=f.read(MAX_BYTES+1)
        if len(raw)>MAX_BYTES: _fail('archive_too_large')
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            infos=z.infolist()
            if len(infos)>MAX_MEMBERS: _fail('too_many_members')
            byname={}
            for info in infos:
                if info.filename in byname: _fail('duplicate_member')
                byname[info.filename]=info
            if any(s['sheet'] not in byname for s in specs): _fail('mapped_member_missing')
            selected=[byname[s['sheet']] for s in specs]
            if any(i.is_dir() for i in selected): _fail('mapped_member_not_file')
            if sum(i.file_size for i in selected)>MAX_MAPPED_BYTES: _fail('mapped_data_too_large')
            needed=[{s['key']} | ({s['link']} if i else set()) for i,s in enumerate(specs)]
            counts=[set() for _ in specs]
            for s in specs[1:]:
                if 'expected_count' in s: counts[s['parent']].add(s['expected_count'])
            if any(a&b for a,b in zip(needed,counts)): _fail('mapping_column_conflict')
            records=[]; consumed=0; total_records=total_cells=0
            for n, (s,info) in enumerate(zip(specs,selected)):
                with z.open(info) as fh:
                    content=fh.read(MAX_MAPPED_BYTES-consumed+1)
                consumed+=len(content)
                if consumed>MAX_MAPPED_BYTES: _fail('mapped_data_too_large')
                reader=csv.reader(io.StringIO(content.decode('utf-8-sig'),newline=''),strict=True)
                header=next(reader,None)
                if not header: _fail('header_missing')
                if len(header)>MAX_COLS: _fail('table_too_large')
                total_cells+=len(header)
                if total_cells>MAX_TOTAL_CELLS: _fail('aggregate_table_limit')
                cols={}
                for name in needed[n]|counts[n]|(engine.fields(n) if engine else set()):
                    if header.count(name)!=1: _fail('mapped_column_missing_or_duplicate')
                    cols[name]=header.index(name)
                rows=[]
                for pos,row in enumerate(reader,2):
                    if pos>MAX_ROWS or len(row)>MAX_COLS: _fail('table_too_large')
                    total_cells+=len(row)
                    if total_cells>MAX_TOTAL_CELLS: _fail('aggregate_table_limit')
                    if not row or all(v=='' for v in row): continue
                    if len(row)!=len(header): _fail('malformed_csv_row')
                    key=lambda name: row[cols[name]].strip() or None
                    total_records+=1
                    if total_records>MAX_TOTAL_RECORDS: _fail('aggregate_table_limit')
                    if engine: engine.feed(n,pos,lambda name:value_rules.text(row[cols[name]]))
                    rows.append({'row':pos,'key':key(s['key']),
                                 'link':key(s['link']) if n else None,
                                 'expected':{k:_count(row[cols[k]]) for k in counts[n]}})
                records.append(rows)
            report=_analyze(records,specs,hashlib.sha256(raw).hexdigest(),0)
            report['schema']='fieldcheck-odk-zip/0.1-LAB'
            del report['unmapped_sheets']
            report['unmapped_members']=len(infos)-len(selected)
            for finding in report['findings']:
                finding['csv_record']=finding.pop('worksheet_row')
            report['position_convention']='CSV logical record number; header record 1; empty records skipped'
            report['limits']='Only declared CSV members of supplied ZIP; ignored members not parsed. Source export scope and repeat coverage unknown. Digest, counts and positions may be sensitive.'
            if engine: report["value_rules"]=engine.finish()
            return report
    except value_rules.RuleError as e: _fail(str(e))
    except InputError: raise
    except Exception: _fail('archive_read_failed')

if __name__ == '__main__':
    raise SystemExit("FieldCheck: use python -m fieldcheck_review")
