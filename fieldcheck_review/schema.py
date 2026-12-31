"""Private header-only discovery for explicitly chosen trusted exports.

This is a local setup aid, not a review, auto-map or file-validity certificate.
"""
from __future__ import annotations
import csv
import io
import json
import stat
import unicodedata
from pathlib import Path, PurePosixPath
from zipfile import ZipFile, ZIP_STORED, ZIP_DEFLATED
from .workbook import MAX_BYTES, MAX_COLS, MAX_ROWS, MAX_TABLES, InputError, _fail, SafeParser
from .odk_zip import MAX_MEMBERS, MAX_MAPPED_BYTES
from ._xlsx_limits import verify_container, WorkbookContainerError

MAX_LABEL_CHARS=1024
MAX_HEADER_CHARS=64*1024
MAX_ALL_HEADER_CHARS=256*1024

def label(v):
    if not isinstance(v,str) or not v.strip() or len(v)>MAX_LABEL_CHARS:
        _fail('schema_invalid_header_label')
    if any(unicodedata.category(c).startswith('C') for c in v):
        _fail('schema_invalid_header_label')
    return v

def table(ordinal,name,columns,fmt):
    name=label(name)
    if not isinstance(columns,list) or not 1<=len(columns)<=MAX_COLS:
        _fail('schema_header_limit')
    cols=[label(c) for c in columns]
    if len(set(cols))!=len(cols):
        _fail('schema_duplicate_header')
    if sum(map(len,cols))>MAX_HEADER_CHARS:
        _fail('schema_header_limit')
    key,link=('_index','_parent_index') if fmt=='workbook' else ('KEY','PARENT_KEY')
    return {'ordinal':ordinal,'name':name,'columns':cols,
            'key_candidates':[key] if key in cols else [],
            'link_candidates':[link] if link in cols else []}

def bounded_lines(stream):
    remaining=MAX_HEADER_CHARS
    while True:
        if remaining<=0:_fail('schema_header_limit')
        line=stream.readline(remaining+1)
        if not line:return
        if len(line)>remaining:_fail('schema_header_limit')
        remaining-=len(line)
        yield line

def zip_header_tables(raw):
    with ZipFile(io.BytesIO(raw)) as z:
        infos=z.infolist()
        if not 1<=len(infos)<=MAX_MEMBERS:_fail('schema_archive_limit')
        seen=set(); selected=[]
        for i in infos:
            if i.filename in seen:_fail('duplicate_member')
            seen.add(i.filename)
            if not i.is_dir() and i.filename.lower().endswith('.csv'):
                p=PurePosixPath(i.filename)
                if (not p.parts or p.is_absolute() or '..' in p.parts or ':' in p.parts[0]
                    or chr(92) in i.filename or stat.S_ISLNK(i.external_attr >> 16)
                    or i.flag_bits & 1 or i.compress_type not in (ZIP_STORED,ZIP_DEFLATED)):
                    _fail('schema_unsupported_member')
                selected.append(i)
        if not 1<=len(selected)<=MAX_TABLES:_fail('schema_table_limit')
        if sum(i.file_size for i in selected)>MAX_MAPPED_BYTES:_fail('mapped_data_too_large')
        result=[]
        total=0
        for j,i in enumerate(selected):
            # Read only enough decoded text for first logical CSV record.
            # This may buffer following bytes; it never traverses or reports body rows.
            with z.open(i) as f, io.TextIOWrapper(f,encoding='utf-8-sig',newline='') as text:
                fields=next(csv.reader(bounded_lines(text),strict=True),None)
            if fields is None:_fail('header_missing')
            t=table(j,i.filename,fields,'odk-zip')
            total+=len(t['name'])+sum(map(len,t['columns']))
            if total>MAX_ALL_HEADER_CHARS:_fail('schema_header_limit')
            result.append(t)
        return result

def workbook_header_tables(raw):
    try:from openpyxl import load_workbook
    except ImportError:_fail('workbook_dependency_missing')
    try:verify_container(raw)
    except WorkbookContainerError as e:_fail(str(e))
    wb=load_workbook(io.BytesIO(raw),read_only=True,data_only=False,keep_links=False)
    try:
        if not 1<=len(wb.sheetnames)<=MAX_TABLES:_fail('schema_table_limit')
        result=[];total=0
        for j,name in enumerate(wb.sheetnames):
            ws=wb[name]
            if (ws.max_row or 0)>MAX_ROWS or (ws.max_column or 0)>MAX_COLS:
                _fail('table_too_large')
            ws.reset_dimensions()
            # The bounded OOXML container preflight reads container bytes; the
            # logical worksheet discovery consumes the header only.
            header=next(ws.iter_rows(max_row=1),None)
            if not header:_fail('header_missing')
            # Check actual header dimensions after reset rather than trusting declared dimensions.
            cells=list(header)
            if len(cells)>MAX_COLS:_fail("schema_header_limit")
            if any(c.data_type in ('f','e') for c in cells):_fail('schema_invalid_header_label')
            t=table(j,name,[c.value for c in cells],'workbook')
            total+=len(t['name'])+sum(map(len,t['columns']))
            if total>MAX_ALL_HEADER_CHARS:_fail('schema_header_limit')
            result.append(t)
        return result
    finally:wb.close()

def inspect_schema(path,fmt):
    """Return local table names/headers and exact known-name candidates only."""
    try:
        if fmt not in ('workbook','odk-zip'):_fail('invalid_schema_format')
        p=Path(path)
        if not p.is_file():_fail('schema_input_unavailable')
        if fmt=='workbook' and p.suffix.casefold()!='.xlsx':
            _fail('workbook_unsupported_package')
        if fmt=='odk-zip' and p.suffix.casefold()!='.zip':
            _fail('schema_unsupported_package')
        with p.open('rb') as f:raw=f.read(MAX_BYTES+1)
        if len(raw)>MAX_BYTES:_fail('schema_input_limit')
        tables=workbook_header_tables(raw) if fmt=='workbook' else zip_header_tables(raw)
        return {'schema':'fieldcheck-local-schema/1','format':fmt,'tables':tables,
                'relationship_confirmation_required':True,
                'scope':'Local private headers only; candidates are exact known-name hints. Confirm all mapped tables, keys, parent paths and optional declared counts. Data rows, coverage and file validity beyond headers are unverified.'}
    except InputError:raise
    except Exception:_fail('schema_read_failed')

def main(argv=None):
    parser=SafeParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('--format',choices=['workbook','odk-zip'],required=True)
    parser.add_argument('--output',type=Path,required=True,help='New private JSON file; contains sensitive headers and filenames.')
    a=parser.parse_args(argv)
    try:
        if a.source.resolve()==a.output.resolve() or a.output.exists() or a.output.is_symlink():
            _fail('output_must_be_new')
        from .__main__ import write_new
        receipt=inspect_schema(a.source,a.format)
        write_new(a.output,json.dumps(receipt,indent=2,ensure_ascii=True)+'\n')
    except InputError as e:parser.exit(2,f'FieldCheck: {e}\n')
    except Exception:parser.exit(2,'FieldCheck: schema_read_or_output_failed\n')
    print('FieldCheck: private header inspection written; mapping confirmation needed.')
    return 0

if __name__=='__main__':raise SystemExit(main())
