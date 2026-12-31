"""Local-only experimental FieldCheck-compatible bounded CSV roster review."""
from __future__ import annotations
import argparse
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import tempfile
import unicodedata
from .roster_reconciliation import reconcile, ReconciliationError, MAX_ROWS, MAX_ROSTER

MAX_INPUT_BYTES=16*1024*1024
MAX_FIELD_CHARS=4096
MAX_COLUMNS=256
MAX_OUTPUT_BYTES=64*1024*1024

class InputError(ValueError):
    pass

class SafeParser(argparse.ArgumentParser):
    def error(self, message):
        # Do not echo raw command-line values (paths, column names, etc.).
        self.exit(2,"FieldCheck roster: invalid arguments; use --help.\n")

def _fail(code):
    raise InputError(code)

def _read_snapshot(path:Path):
    flags=os.O_RDONLY|getattr(os,"O_BINARY",0)|getattr(os,"O_NONBLOCK",0)
    fd=os.open(path,flags)
    try:
        f=os.fdopen(fd,"rb")
    except Exception:
        os.close(fd)
        raise
    with f:
        before=os.fstat(f.fileno())
        if not stat.S_ISREG(before.st_mode):
            _fail("not_regular_file")
        if before.st_size>MAX_INPUT_BYTES:
            _fail("input_limit")
        blob=f.read(MAX_INPUT_BYTES+1)
        after=os.fstat(f.fileno())
        if len(blob)>MAX_INPUT_BYTES:
            _fail("input_limit")
        if (before.st_size,before.st_mtime_ns,before.st_dev,before.st_ino)!=(after.st_size,after.st_mtime_ns,after.st_dev,after.st_ino) or len(blob)!=before.st_size:
            _fail("input_changed")
    try:
        text=blob.decode("utf-8-sig",errors="strict")
    except UnicodeError:
        _fail("invalid_utf8")
    if "\x00" in text:
        _fail("nul_in_csv")
    return text,hashlib.sha256(blob).hexdigest()

def _valid_header(h):
    return bool(h and len(h)<=128 and h==h.strip()
                and all(not unicodedata.category(c).startswith("C") for c in h))

def _csv_rows(text,requested,*,roster_mode):
    maximum=MAX_ROSTER if roster_mode else MAX_ROWS
    old=csv.field_size_limit(MAX_FIELD_CHARS)
    try:
        reader=csv.reader(io.StringIO(text,newline=""),strict=True)
        headers=next(reader,None)
        if headers is None or not 1<=len(headers)<=MAX_COLUMNS or any(not _valid_header(h) for h in headers) or len(set(headers))!=len(headers):
            _fail("invalid_csv_header")
        if any(c not in headers for c in requested) or len(set(requested))!=len(requested):
            _fail("invalid_column_selection")
        indices=[headers.index(c) for c in requested]
        rows=[]
        for pos,row in enumerate(reader,1):
            if pos>maximum:
                _fail("record_limit")
            if len(row)!=len(headers):
                if roster_mode:
                    _fail("malformed_roster_row")
                rows.append(None)  # retain local logical record position
                continue
            if roster_mode:
                rows.append(row[indices[0]])
            else:
                rows.append((row[indices[0]],row[indices[1]]))
    except csv.Error:
        _fail("invalid_or_oversize_csv")
    finally:
        csv.field_size_limit(old)
    return rows

def write_new(path:Path,payload:str):
    """Same no-overwrite hard-link publication pattern as existing FieldCheck.

    Staged bytes are private on POSIX. Parent directory must be trusted;
    no fallback if the filesystem cannot publish by hard link.
    """
    fd,stage=tempfile.mkstemp(prefix=".fieldcheck-roster-",suffix=".tmp",dir=path.parent)
    try:
        with os.fdopen(fd,"w",encoding="utf-8",newline="\n") as f:
            if os.name=="posix" and stat.S_IMODE(os.fstat(f.fileno()).st_mode)&0o077:
                _fail("private_output_permission")
            f.write(payload)
            f.flush()
            os.fsync(f.fileno())
        os.link(stage,path)
    finally:
        os.unlink(stage)

def main(argv=None):
    parser=SafeParser(prog="fieldcheck_review.roster_cli",description=__doc__)
    parser.add_argument("submissions",type=Path,help="Local submissions CSV")
    parser.add_argument("--id-column",required=True)
    parser.add_argument("--disposition-column",required=True,
                        help="Exact statuses: complete, noncontact, refused, incomplete, ineligible, other")
    parser.add_argument("--roster",type=Path,help="Explicitly supplied authorized local sample roster CSV")
    parser.add_argument("--roster-id-column",help="Exact ID column of the supplied roster")
    parser.add_argument("--output",type=Path,required=True,help="New JSON path in trusted private directory")
    parser.add_argument("--detail-json",action="store_true",help="Explicit private positional review; never publish it")
    args=parser.parse_args(argv)
    try:
        if bool(args.roster is not None)!=bool(args.roster_id_column is not None):
            _fail("incomplete_roster_selection")
        if os.path.lexists(args.output):
            _fail("output_exists")
        # Refuse same pathname even for unusual aliases, with no writes.
        if args.submissions.resolve()==args.output.resolve() or (args.roster is not None and args.roster.resolve()==args.output.resolve()):
            _fail("source_output_conflict")
        st,sh=_read_snapshot(args.submissions)
        rows=_csv_rows(st,(args.id_column,args.disposition_column),roster_mode=False)
        roster=None
        rh=None
        if args.roster is not None:
            rt,rh=_read_snapshot(args.roster)
            roster=_csv_rows(rt,(args.roster_id_column,),roster_mode=True)
        result=reconcile(rows,roster=roster)
        if args.detail_json:
            # Content hashes only in explicitly private detailed output.
            config={"ID":args.id_column,"disposition":args.disposition_column,
                    "roster_id":args.roster_id_column,"schema":1}
            config_hash=hashlib.sha256(json.dumps(config,sort_keys=True,ensure_ascii=True).encode()).hexdigest()
            document={"scope":"supplied_csv_roster_reconciliation_only_not_verified_study_coverage",
                      "receipt":{"submissions_sha256":sh,"roster_sha256":rh,"selection_sha256":config_hash},
                      "local_review":result.local_review}
        else:
            document=result.shareable
        payload=json.dumps(document,sort_keys=True,ensure_ascii=True,indent=2,allow_nan=False)+"\n"
        if len(payload.encode("utf-8"))>MAX_OUTPUT_BYTES:
            _fail("output_limit")
        write_new(args.output,payload)
    except (InputError,ReconciliationError,OSError,ValueError,OverflowError,RuntimeError):
        # Never print raw exception messages, data, column names, IDs or paths.
        parser.exit(2,"FieldCheck roster: could not complete local review; check CSV format, columns, roster, limits and new output path. No report overwritten.\n")
    print("FieldCheck roster: review saved.")
    return 0

if __name__=="__main__":
    raise SystemExit(main())
