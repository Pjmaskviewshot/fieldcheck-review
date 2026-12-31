# FieldCheck Review data handling and limits

- Source and mapping are read-only. No remote calls, telemetry, accounts or
  credentials are part of the supported local desktop and command-line workflows. The module reads the supplied
  local file, holds bounded working data in process memory, and saves only
  the report selected by the operator. Dependencies and operating-system
  facilities are outside the tool's guarantees.
- Default Markdown contains mapped table ordinals, counts, positional findings,
  and scope limitations. It omits raw identifiers, raw values, sheet/member
  labels, paths and source hash. This is **not anonymization**. Counts and row
  positions can still be sensitive, especially in small communities.
- `--detail-json` also records source SHA-256 and complete finding positions.
  Keep it local unless a data steward authorizes its disclosure. Use a private
  directory under your control. POSIX staged output is checked to exclude
  group/other permission bits; Windows depends on inherited ACL. The CLI creates
  no new target until the report is flushed and linked to its name without
  overwrite; a crash may leave a hidden private stage. If cleanup fails after a successful link, a complete target may already exist; check before retrying.
- No support for untrusted, malicious, encrypted, signed/macro-capable or
  arbitrary spreadsheets. XLSX is restricted to ordinary `.xlsx` OOXML
  container, <=32 MiB original bytes, <=2,048 entries, <=16 MiB per expanded
  member and <=64 MiB total expanded content; actual decompressed byte counts
  checked before openpyxl reads the exact bytes. Reject duplicate/unsafe
  member paths, encryption, unsupported compression, binary/macro-like
  packages, non-UTF-8 XML, XML DTD/entity declarations. These checks may reject
  some otherwise valid XLSX packages and are not a hostile-file sandbox.
- ZIP CSV input <=32 MiB original, <=4,096 entries, <=32 MiB total selected
  decompressed CSV data, reads explicitly mapped members only and extracts
  nothing. No claim that ignored members are trusted or that export scope is
  known. Synthetic ODK-shaped ZIP remains experimental.
- Explicit mapping <=64 KiB; up to 32 mapped tables, 100,000 logical data rows
  per table (header included separately), 512 columns, aggregate 100,000
  nonempty mapped data records, 2,000,000 parsed mapped cells incl headers
  and blanks. Input storage/row shapes and parser memory overhead can still
  vary; these are finite admission bounds, not a universal memory/time
  guarantee. No large-file production claim.
- Never assume a parent with no child is an error, treat a linked row as a
  unique person, or infer full coverage from a clean review. Resolve the
  position in the original with its authorized data steward.

- Roster review uses explicitly chosen local CSV inputs and disposition vocabulary. Generic JSON suppresses detailed counts and positions; private detail can include counts and logical record positions. No roster means unknown supplied-roster receipt; overall study coverage always remains unknown. Neither mode authenticates interviews, proves consent, or guarantees anonymity.
