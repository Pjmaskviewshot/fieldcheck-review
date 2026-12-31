"""Bounded positional roster reconciliation; local-only, no I/O."""
from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
import unicodedata

MAX_ROWS = 100_000
MAX_ROSTER = 100_000
MAX_ID_CHARS = 128
MAX_ID_UTF8 = 512
PUBLIC_MIN_ROSTER = 10
# Host must map form-specific codes explicitly to this vocabulary.
DISPOSITIONS = frozenset(("complete","noncontact","refused","incomplete","ineligible","other"))

class ReconciliationError(ValueError):
    """Safe fixed-text request error; never embeds supplied identifiers."""

@dataclass(frozen=True)
class Reconciliation:
    # The positional report is local-review-only, never publish implicitly.
    local_review: dict
    shareable: dict

def _iter_bounded(value, maximum, invalid, excess):
    if isinstance(value,(str,bytes,bytearray,Mapping)):
        raise ReconciliationError(invalid)
    try:
        it=iter(value)
    except Exception:
        raise ReconciliationError(invalid) from None
    pos=0
    while True:
        try:
            item=next(it)
        except StopIteration:
            return
        except Exception:
            raise ReconciliationError(invalid) from None
        pos+=1
        if pos>maximum:
            raise ReconciliationError(excess)
        yield pos,item

def _id_state(value):
    # No Unicode normalization, trimming, case-folding, coercion or auto-match.
    if value is None:
        return "missing"
    if type(value) is not str or len(value)>MAX_ID_CHARS:
        return "malformed"
    if not value or value.isspace():
        return "missing"
    if value!=value.strip() or any(unicodedata.category(c).startswith("C") for c in value):
        return "malformed"
    try:
        if len(value.encode("utf-8",errors="strict"))>MAX_ID_UTF8:
            return "malformed"
    except UnicodeError:
        return "malformed"
    return "known"

def _build_roster(roster):
    if roster is None:
        return None
    positions={}
    for pos,item in _iter_bounded(roster,MAX_ROSTER,"Roster must be an iterable of identifiers.","Roster limit exceeded; no report generated."):
        if _id_state(item)!="known":
            raise ReconciliationError("Roster contains missing or malformed identifier; no report generated.")
        if item in positions:
            raise ReconciliationError("Roster contains duplicate identifier; no report generated.")
        positions[item]=pos
    return positions

def reconcile(submissions: Iterable, *, roster: Iterable | None = None) -> Reconciliation:
    """Consume (sample_id, explicit_disposition) pairs in local record order.

    No roster means coverage unknown, not zero. A supplied empty roster means
    the intended list contains zero records; ratio undefined. A malformed row
    is retained exactly once with a one-based position and review reason.
    This only reconciles supplied rows against the supplied roster, not full
    study coverage, validity, consent, or fieldwork completeness.
    """
    roster_positions=_build_roster(roster)
    known_roster=roster_positions is not None
    rows=[]
    groups=defaultdict(list)
    # No raw identifiers stored in result; mapping lives only for computation.
    for pos,item in _iter_bounded(submissions,MAX_ROWS,"Submissions must be an iterable of row pairs.","Submission limit exceeded; no report generated."):
        malformed_row=type(item) not in (tuple,list) or len(item)!=2
        sample_id,style=(None,None) if malformed_row else item
        identity=_id_state(sample_id)
        disposition=style if type(style) is str and len(style)<=10 and style in DISPOSITIONS else "unknown"
        roster_position=roster_positions.get(sample_id) if known_roster and identity=="known" else None
        if identity!="known":
            membership="unknown_id"
        elif not known_roster:
            membership="unknown_no_roster"
        else:
            membership="in_sample" if roster_position is not None else "out_of_sample"
        review=[]
        if malformed_row:review.append("malformed_row")
        if identity=="missing":review.append("missing_id")
        if identity=="malformed":review.append("malformed_id")
        if disposition=="unknown":review.append("unknown_disposition")
        if membership=="out_of_sample":review.append("out_of_sample")
        record={
            "position":pos,"identity":identity,"disposition":disposition,
            "membership":membership,"roster_position":roster_position,
            "review":review,
        }
        rows.append(record)
        if identity=="known":
            groups[sample_id].append(pos)
    # Duplicate observed identities independent of roster membership.
    duplicate_groups=[]
    for sample_id,positions in groups.items():
        if len(positions)>1:
            duplicate_groups.append(list(positions))
            for pos in positions:
                rows[pos-1]["review"].append("duplicate_id")
    duplicate_groups.sort()
    if known_roster:
        received={row["roster_position"] for row in rows if row["membership"]=="in_sample"}
        complete={row["roster_position"] for row in rows if row["membership"]=="in_sample" and row["disposition"]=="complete"}
        duplicate_sample_positions={rows[ps[0]-1]["roster_position"] for ps in duplicate_groups if rows[ps[0]-1]["roster_position"] is not None}
        # Unknown dispositions are not declared non-complete; distinguish.
        received_unknown={row["roster_position"] for row in rows if row["membership"]=="in_sample" and row["disposition"]=="unknown"}
        noncomplete_only=received-complete-received_unknown
        unknown_disposition=received_unknown-complete
        missing_positions=sorted(set(roster_positions.values())-received)
        size=len(roster_positions)
        summary={
            "coverage_status":"known_supplied_roster" if size else "empty_supplied_roster",
            "roster_size":size,
            "received_distinct":len(received),
            "coverage_ratio":{"numerator":len(received),"denominator":size} if size else None,
            "distinct_complete_status":len(complete),
            "unambiguous_complete_status":len(complete-duplicate_sample_positions),
            "unreceived_roster_positions":missing_positions,
            "noncomplete_only_roster_positions":sorted(noncomplete_only),
            "unknown_disposition_without_complete_roster_positions":sorted(unknown_disposition),
            "out_of_sample_row_positions":[r["position"] for r in rows if r["membership"]=="out_of_sample"],
        }
        share_status=("empty_supplied_roster" if not size else
                      "suppressed_small_sample" if size<PUBLIC_MIN_ROSTER else
                      "available_private_review")
    else:
        summary={
            "coverage_status":"unknown_missing_roster","roster_size":None,
            "received_distinct":None,"coverage_ratio":None,
            "distinct_complete_status":None,"unambiguous_complete_status":None,
            "unreceived_roster_positions":None,"noncomplete_only_roster_positions":None,
            "unknown_disposition_without_complete_roster_positions":None,
            "out_of_sample_row_positions":None,
        }
        share_status="unknown_missing_roster"
    summary.update({
        "submitted_rows":len(rows),
        "completed_submission_rows":sum(r["disposition"]=="complete" for r in rows),
        "duplicate_id_groups":duplicate_groups,
        "unknown_id_row_positions":[r["position"] for r in rows if r["identity"]!="known"],
        "missing_id_row_positions":[r["position"] for r in rows if r["identity"]=="missing"],
        "malformed_id_row_positions":[r["position"] for r in rows if r["identity"]=="malformed"],
        "malformed_row_positions":[r["position"] for r in rows if "malformed_row" in r["review"]],
        "rows_needing_identity_or_disposition_review":sum(bool(r["review"]) for r in rows),
    })
    local={"summary":summary,"rows":rows}
    # Privacy default: even above the example minimum, suppress detailed
    # count/position data pending an explicit separately reviewed policy.
    return Reconciliation(local,{"coverage_status":share_status,"aggregate_counts":None})
