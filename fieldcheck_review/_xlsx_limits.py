"""Bounded OOXML preflight for trusted, ordinary XLSX exports only."""
from __future__ import annotations
from io import BytesIO
from pathlib import PurePosixPath
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED
import stat

MAX_CONTAINER_MEMBERS = 2048
MAX_EXPANDED_BYTES = 64 * 1024 * 1024
MAX_MEMBER_BYTES = 16 * 1024 * 1024
CHUNK = 64 * 1024


class WorkbookContainerError(ValueError):
    """Internal constant error code; never include raw XML or file names."""


def reject(code: str):
    raise WorkbookContainerError(code)


def verify_container(raw: bytes) -> None:
    """Bound actual decompression, not only ZIP trailer metadata.

    This is *not* a general hostile-file sandbox or malware scanner. Restrict
    ZIP methods, duplicate/unsafe names, encrypted/macro-like packages, and XML
    DTD/entity syntax before handing the exact same bytes to openpyxl.
    """
    try:
        with ZipFile(BytesIO(raw)) as archive:
            infos = archive.infolist()
            if not 1 <= len(infos) <= MAX_CONTAINER_MEMBERS:
                reject("workbook_container_limit")
            names = set()
            total_declared = 0
            for info in infos:
                name = info.filename
                p = PurePosixPath(name)
                if (not name or p.is_absolute() or "\\" in name or ":" in p.parts[0]
                    or ".." in p.parts or not p.parts or name.casefold() in names
                    or stat.S_ISLNK(info.external_attr >> 16)):
                    reject("workbook_container_member")
                names.add(name.casefold())
                if info.flag_bits & 1 or info.compress_type not in (ZIP_STORED, ZIP_DEFLATED):
                    reject("workbook_container_member")
                if "vbaproject" in name.casefold() or name.casefold().endswith(".bin"):
                    reject("workbook_unsupported_package")
                if info.file_size > MAX_MEMBER_BYTES:
                    reject("workbook_container_limit")
                total_declared += info.file_size
                if total_declared > MAX_EXPANDED_BYTES:
                    reject("workbook_container_limit")
            if not {"[content_types].xml", "xl/workbook.xml"}.issubset(names):
                reject("workbook_unsupported_package")
            actual_total = 0
            for info in infos:
                if info.is_dir():
                    continue
                xml_part = info.filename.casefold().endswith((".xml", ".rels"))
                xml = bytearray() if xml_part else None
                member_count = 0
                with archive.open(info) as member:
                    while True:
                        remaining = min(MAX_MEMBER_BYTES - member_count,
                                        MAX_EXPANDED_BYTES - actual_total)
                        chunk = member.read(min(CHUNK, remaining + 1))
                        if not chunk:
                            break
                        member_count += len(chunk)
                        actual_total += len(chunk)
                        if member_count > MAX_MEMBER_BYTES or actual_total > MAX_EXPANDED_BYTES:
                            reject("workbook_container_limit")
                        if xml is not None:
                            xml.extend(chunk)
                if member_count != info.file_size:
                    reject("workbook_container_member")
                if xml is not None:
                    # Restrict ordinary exported OOXML markup to UTF-8 and reject
                    # DTD/entity syntax. This prefilter is not XML sandboxing.
                    try:
                        data = xml.decode("utf-8-sig")
                    except UnicodeError:
                        reject("workbook_unsupported_xml")
                    upper = data.upper()
                    if "\x00" in data or "<!DOCTYPE" in upper or "<!ENTITY" in upper:
                        reject("workbook_unsupported_xml")
                    if info.filename.casefold() == "[content_types].xml":
                        if "MACROENABLED" in upper or "VBAPROJECT" in upper:
                            reject("workbook_unsupported_package")
    except WorkbookContainerError:
        raise
    except (ValueError, OSError, RuntimeError, NotImplementedError):
        reject("workbook_container_member")
    except Exception:
        reject("workbook_read_failed")
