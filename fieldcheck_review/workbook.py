"""FieldCheck native Kobo-style workbook relation audit, experimental only."""
from __future__ import annotations
import argparse
import collections
import hashlib
import json
import math
import sys
import warnings
from pathlib import Path
from typing import Any
from ._xlsx_limits import verify_container, WorkbookContainerError
from . import value_rules

MAX_BYTES = 32 * 1024 * 1024
MAX_ROWS = 100_001  # header included
MAX_COLS = 512
MAX_TABLES = 32
MAX_TOTAL_RECORDS = 100_000
MAX_TOTAL_CELLS = 2_000_000

class InputError(Exception):
    """Only constant, privacy-minimized error codes leave the adapter."""


def _fail(code: str):
    raise InputError(code)


def _mapping(obj: Any) -> list[dict]:
    if not isinstance(obj, dict) or set(obj) != {'tables'}:
        _fail('invalid_mapping')
    specs = obj['tables']
    if not isinstance(specs, list) or not 1 <= len(specs) <= MAX_TABLES:
        _fail('invalid_mapping')
    seen = set()
    for idx, spec in enumerate(specs):
        allowed = {'sheet', 'key'} if idx == 0 else {'sheet', 'key', 'parent', 'link', 'expected_count'}
        required = {'sheet', 'key'} if idx == 0 else {'sheet', 'key', 'parent', 'link'}
        if not isinstance(spec, dict) or not required <= set(spec) <= allowed:
            _fail('invalid_mapping')
        for field in ('sheet', 'key', 'link', 'expected_count'):
            if field in spec and (not isinstance(spec[field], str) or not spec[field].strip()):
                _fail('invalid_mapping')
        if spec['sheet'] in seen:
            _fail('duplicate_sheet_mapping')
        seen.add(spec['sheet'])
        if idx and (type(spec['parent']) is not int or not 0 <= spec['parent'] < idx):
            _fail('parent_must_precede_child')
    return specs


def _key(cell):
    if cell is None:
        return None
    value = cell.value
    if value is None:
        return None
    if cell.data_type in ('f', 'e') or isinstance(value, bool):
        _fail('unsupported_link_cell')
    if isinstance(value, str):
        return value.strip() or None
    if isinstance(value, int):
        if abs(value) > 2**53 - 1:
            _fail('unsafe_numeric_link')
        return str(value)
    if isinstance(value, float) and math.isfinite(value) and value.is_integer() and abs(value) <= 2**53 - 1:
        return str(int(value))
    _fail('unsupported_link_cell')


def _expected(cell):
    if cell is None:
        return None
    value = cell.value
    if cell.data_type in ('f','e') or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)) and math.isfinite(value) and value >= 0 and value <= MAX_ROWS and value == int(value):
        return int(value)
    if isinstance(value, str):
        value = value.strip()
        if value.isascii() and value.isdecimal() and len(value) <= 8 and int(value) <= MAX_ROWS:
            return int(value)
    return None


def receipt(input_path: Path, mapping: dict, rules=None) -> dict:
    """Explicit same-file nested mapping. No raw values or sheet names in result."""
    try:
        from openpyxl import load_workbook
    except ImportError:
        _fail('workbook_dependency_missing')
    if Path(input_path).suffix.casefold() != '.xlsx':
        _fail('workbook_unsupported_package')
    specs = _mapping(mapping)
    try: engine = value_rules.RuleEngine(rules,len(specs)) if rules is not None else None
    except value_rules.RuleError as e: _fail(str(e))
    if Path(input_path).stat().st_size > MAX_BYTES:
        _fail('workbook_too_large')
    with Path(input_path).open('rb') as fh:
        raw = fh.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        _fail('workbook_too_large')
    try:
        verify_container(raw)
    except WorkbookContainerError as e:
        _fail(str(e))
    # Read the same bytes we identify; do not silently hash a second file version.
    import io
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            wb = load_workbook(io.BytesIO(raw), read_only=True, data_only=False, keep_links=False)
            try:
                if any(s['sheet'] not in wb.sheetnames for s in specs):
                    _fail('mapped_sheet_missing')
                needed = [set([s['key']] + ([s['link']] if i else [])) for i,s in enumerate(specs)]
                count_fields = [set() for _ in specs]
                for i,s in enumerate(specs[1:], 1):
                    if 'expected_count' in s:
                        count_fields[s['parent']].add(s['expected_count'])
                # A numeric expected-count field must not also be an identifier field.
                if any(a & b for a,b in zip(needed,count_fields)):
                    _fail('mapping_column_conflict')
                data = []
                total_records = total_cells = 0
                for idx,spec in enumerate(specs):
                    ws = wb[spec['sheet']]
                    if (ws.max_row or 0) > MAX_ROWS or (ws.max_column or 0) > MAX_COLS:
                        _fail('table_too_large')
                    # Read actual dimensions instead of trusting stale worksheet metadata.
                    ws.reset_dimensions()
                    rows = ws.iter_rows()
                    header = next(rows, None)
                    if not header:
                        _fail('header_missing')
                    vals = [c.value for c in header]
                    total_cells += len(vals)
                    if total_cells > MAX_TOTAL_CELLS: _fail('aggregate_table_limit')
                    if len(vals) > MAX_COLS:
                        _fail('table_too_large')
                    cols = {}
                    for name in needed[idx] | count_fields[idx] | (engine.fields(idx) if engine else set()):
                        positions = [i for i,v in enumerate(vals[:MAX_COLS]) if v == name]
                        if len(positions) != 1:
                            _fail('mapped_column_missing_or_duplicate')
                        cols[name] = positions[0]
                    records=[]
                    for rownum,row in enumerate(rows, 2):
                        if rownum > MAX_ROWS or len(row) > MAX_COLS:
                            _fail('table_too_large')
                        total_cells += len(row)
                        if total_cells > MAX_TOTAL_CELLS: _fail('aggregate_table_limit')
                        if all(c.value is None for c in row):
                            continue
                        cell_at=lambda col: row[col] if col < len(row) else None
                        keys={name:_key(cell_at(col)) for name,col in cols.items() if name in needed[idx]}
                        expected={name:_expected(cell_at(cols[name])) for name in count_fields[idx]}
                        total_records += 1
                        if total_records > MAX_TOTAL_RECORDS: _fail('aggregate_table_limit')
                        if engine: engine.feed(idx,rownum,lambda name:value_rules.cell_value(cell_at(cols[name])))
                        records.append({'row':rownum,'key':keys[spec['key']],
                                        'link':keys[spec['link']] if idx else None,'expected':expected})
                    data.append(records)
                extra = len(wb.sheetnames)-len(specs)
            finally:
                wb.close()
        output=_analyze(data,specs,hashlib.sha256(raw).hexdigest(),extra)
        if engine: output["value_rules"]=engine.finish()
        return output
    except value_rules.RuleError as e:
        _fail(str(e))
    except InputError:
        raise
    except Exception:
        _fail('workbook_read_failed')


def _analyze(data, specs, digest, extra):
    indexes=[]; findings=[]; root_connected=[]; tables=[]; edges=[]
    def finding(t,row,kind,child=None):
        item={'table':t,'worksheet_row':row,'kind':kind}
        if child is not None:
            item['child_table']=child
        findings.append(item)
    for t,rows in enumerate(data):
        keys=collections.defaultdict(list)
        for p in rows:
            if p['key'] is None:
                finding(t,p['row'],'blank_key')
            else:
                keys[p['key']].append(p['row'])
        for positions in keys.values():
            if len(positions)>1:
                for pos in positions:
                    finding(t,pos,'duplicate_key')
        indexes.append(keys)
        tables.append({'table':t,'records':len(rows),'distinct_nonblank_keys':len(keys)})
        if t==0:
            root_connected.append({p['row'] for p in rows if p['key'] is not None and len(keys[p['key']])==1})
            continue
        spec=specs[t]; par=spec['parent']; pidx=indexes[par]; p_rows=data[par]
        counts=collections.Counter(dict.fromkeys(('linked','blank_link','orphan','ambiguous'),0))
        linked=collections.Counter(); anchored=set(); upstream_unresolved=0
        for r in rows:
            link=r['link']; pos=r['row']
            if link is None:
                kind='blank_link'
            elif link not in pidx:
                kind='orphan'
            elif len(pidx[link])!=1:
                kind='ambiguous'
            else:
                kind='linked'; linked[link]+=1
                if pidx[link][0] in root_connected[par]:
                    anchored.add(pos)
                else:
                    upstream_unresolved+=1; finding(t,pos,'upstream_parent_unresolved')
            counts[kind]+=1
            if kind!='linked': finding(t,pos,kind)
        root_connected.append(anchored)
        edge={'parent_table':par,'child_table':t,'direct_link_counts':dict(counts),
              'linked_and_root_connected':len(anchored),'linked_but_upstream_unresolved':upstream_unresolved,
              'parents_without_direct_linked_child':sum(len(v)==1 and linked[k]==0 for k,v in pidx.items()),
              'count_rule':None}
        if 'expected_count' in spec:
            outcome=collections.Counter(dict.fromkeys(('matched','mismatched','not_evaluable'),0))
            for p in p_rows:
                key=p['key']; exp=p['expected'][spec['expected_count']]
                if key is None or len(pidx[key])!=1 or exp is None or p['row'] not in root_connected[par]:
                    kind='not_evaluable'; finding(par,p['row'],'count_rule_not_evaluable',t)
                elif linked[key]!=exp:
                    kind='mismatched'; finding(par,p['row'],'expected_count_mismatch',t)
                else: kind='matched'
                outcome[kind]+=1
            edge['count_rule']=dict(outcome)
        edges.append(edge)
    findings.sort(key=lambda x:(x['table'],x['worksheet_row'],x['kind'],x.get('child_table',-1)))
    return {'schema':'fieldcheck-native-workbook/0.2-LAB','input_sha256':digest,'tables':tables,'edges':edges,
            'unmapped_sheets':extra,'repeat_coverage':'unknown_even_when_all_mapped_links_and_rules_match',
            'findings':findings,'position_convention':'worksheet row; header row 1; wholly blank rows skipped',
            'limits':'Only explicit same-workbook mapping. No verified people, completeness or anonymization claim. Hash, counts and positions may still be sensitive.'}


class SafeParser(argparse.ArgumentParser):
    def error(self,message):
        self.exit(2,'FieldCheck: invalid_arguments\n')


# The adapters are internal implementation modules, not separate public commands.
if __name__ == '__main__':
    raise SystemExit("FieldCheck: use python -m fieldcheck_review")
