"""Reconcile a reviewed campaign to an onboarding booking ledger, offline."""

import csv
import json
import re
from datetime import date
from urllib.parse import parse_qs, urlsplit

from . import ledger, queue, warehouse
from .errors import MktgError
from .workspace import config, parse_time, scoped

CODE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}")
REQUESTS = ["request_id", "requested_on", "campaign_id", "source", "is_test"]
BOOKINGS = ["booking_id", "request_id", "campaign_id", "booked_on", "updated_on", "status", "booked_usd"]


def _date(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("expected a YYYY-MM-DD date")
    return date.fromisoformat(value)


def _brief(root, code, now):
    if not CODE.fullmatch(code):
        raise MktgError("supply a campaign ID using letters, digits, hyphens, underscores or dots")
    folder = scoped(root, "campaigns/" + code)
    path = scoped(root, folder / "brief.json")
    if not path.is_file():
        raise MktgError("missing campaigns/" + code + "/brief.json")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("campaign_id") != code:
        raise MktgError("campaign_id must match the directory name", path="brief.json")
    allowed = {
        "campaign_id",
        "queue_id",
        "batch",
        "version",
        "landing_url",
        "question",
        "start",
        "end",
        "window_days",
        "through",
        "request_rows",
        "booking_rows",
    }
    if set(data) - allowed:
        raise MktgError("unexpected fields in the public-facing brief", path="brief.json")
    for field in ("queue_id", "batch", "landing_url", "question"):
        if not isinstance(data.get(field), str) or not data[field].strip():
            raise MktgError(f"expected nonempty {field}", path="brief.json")
    for field in ("version", "window_days", "request_rows", "booking_rows"):
        if type(data.get(field)) is not int or data[field] < 0:
            raise MktgError(f"expected nonnegative integer {field}", path="brief.json")
    if data["window_days"] > 365:
        raise MktgError("window_days must be between 0 and 365", path="brief.json")
    url = urlsplit(data["landing_url"])
    if (
        url.scheme != "https"
        or not url.hostname
        or url.username is not None
        or parse_qs(url.query, keep_blank_values=True).get("utm_id") != [code]
    ):
        raise MktgError("use an HTTPS landing URL with one matching utm_id", path="brief.json")
    start, end, through = (_date(data.get(key)) for key in ("start", "end", "through"))
    if not start <= end <= through < now.date():
        raise MktgError(
            "require start <= end <= through, with through a completed UTC day", path="brief.json"
        )
    return folder, data, start, end, through


def _publication(root, brief, start, now):
    item = queue.get(root, brief["queue_id"])
    events = ledger.read(root)
    if (
        item.id != brief["queue_id"]
        or item.status != "live"
        or item.fields["action"] != "publish_post"
        or item.fields["version"] != brief["version"]
        or item.fields.get("batch") != brief["batch"]
    ):
        raise MktgError(
            "expected a live post matching the brief's batch and version",
            fix="For the fictional follow-up, initialize a new workspace with --example --after-launch.",
        )
    error = queue.integrity(item, events)
    if error:
        raise MktgError(error)
    if brief["landing_url"] not in item.body.split():
        raise MktgError("the landing URL must match the standalone link in the approved copy")
    queue.dependency_check(root, item, events)
    live = queue.last_state(events, item.id)
    decisions = [e for e in events if e.get("item") == item.id and e.get("event") in queue.STATES]
    approval = decisions[-2] if len(decisions) > 1 else {}
    if approval.get("event") != "approved" or any(
        approval.get(k) != live.get(k) for k in ("version", "sha256", "review_sha256", "action", "channel")
    ):
        raise MktgError("the exact post needs a recorded approval before publication")
    published = parse_time(live.get("ts"))
    if parse_time(approval.get("ts")) > published or published.date() >= start:
        raise MktgError("require approval before publication and a cohort starting after launch day")
    url = live.get("url")
    if not isinstance(url, str) or not url.strip():
        raise MktgError("missing publication receipt URL")
    warehouse.verify_post(root, item.id, item.fields["channel"], url, published, now)
    return {
        "item": item.id,
        "version": live["version"],
        "approved_at": approval["ts"],
        "published_at": live["ts"],
        "url": url,
        "copy": item.body.strip(),
        "sha256": live["sha256"],
    }


def _rows(path, fields, expected, through):
    """Validate a complete, already scoped export before calculating any totals."""
    with path.open(encoding="utf-8-sig", newline="") as stream:
        records = csv.DictReader(stream, strict=True)
        if sorted(records.fieldnames or []) != sorted(fields):
            raise ValueError(f"expected columns {', '.join(fields)}")
        count = 0
        for raw in records:
            count += 1
            if None in raw or None in raw.values():
                raise ValueError(f"line {records.line_num}: wrong number of columns")
            row = {k: v.strip() for k, v in raw.items()}
            try:
                for key, value in row.items():
                    if key == "source" and value.lower() == "(not set)":
                        row[key] = ""
                        continue
                    if key in ("campaign_id", "source") and not value:
                        continue
                    if key.endswith("_on"):
                        row[key] = _date(value)
                        if row[key] > through:
                            raise ValueError(f"{key} is after the agreed export cutoff")
                    elif key == "booked_usd":
                        if not re.fullmatch(r"[0-9]{1,12}(?:\.[0-9]{1,2})?", value):
                            raise ValueError(
                                "booked_usd needs a nonnegative USD amount with at most two decimals"
                            )
                        whole, _, fraction = value.partition(".")
                        row[key] = 100 * int(whole) + int(fraction.ljust(2, "0"))
                    elif key == "is_test":
                        if value.lower() not in ("true", "false"):
                            raise ValueError("is_test must be true or false")
                        row[key] = value.lower() == "true"
                    elif key == "status":
                        if value not in ("booked", "rescheduled", "cancelled"):
                            raise ValueError("expected booked, rescheduled or cancelled")
                    elif not CODE.fullmatch(value):
                        raise ValueError(f"{key} must be a short ID or code")
            except ValueError as exc:
                raise ValueError(f"line {records.line_num}: {exc}") from exc
            yield row
        if count != expected:
            raise ValueError(f"expected {expected} exported rows, found {count}")


def _export(root, folder, name, fields, expected, through):
    try:
        yield from _rows(scoped(root, folder / name), fields, expected, through)
    except (csv.Error, ValueError, OSError) as exc:
        raise MktgError(str(exc), path=name) from exc


def _records(root, folder, brief, start, end, through):
    requests = {}
    for row in _export(root, folder, "requests.csv", REQUESTS, brief["request_rows"], through):
        key = row["request_id"]
        if not start <= row["requested_on"] <= end:
            raise MktgError(f"{key} is outside this request cohort")
        if requests.setdefault(key, row) != row:
            raise MktgError(f"{key} has conflicting request records")

    # A contract keeps one booking and request ID. Changes in schedule or
    # cancellation update its status, never its original booking date.
    history = {}
    by_request = {}
    for row in _export(root, folder, "bookings.csv", BOOKINGS, brief["booking_rows"], through):
        key, rid = row["booking_id"], row["request_id"]
        if rid not in requests:
            raise MktgError(f"{key} has an unmatched request ID. Sales operations must reconcile the export.")
        if not requests[rid]["requested_on"] <= row["booked_on"] <= row["updated_on"]:
            raise MktgError(f"{key} needs request, booking and update dates in order")
        if by_request.setdefault(rid, key) != key:
            raise MktgError(f"{rid} has multiple booking IDs. Supply one contract per request.")
        changes = history.setdefault(key, {})
        if changes.setdefault(row["updated_on"], row) != row:
            raise MktgError(f"{key} has conflicting updates on the same day")
    latest = {}
    updates = 0
    for key, changes in history.items():
        first = changes[min(changes)]
        if first["status"] != "booked" or first["booked_on"] != first["updated_on"]:
            raise MktgError(f"{key} needs the original booked event")
        last = max(changes)
        for day, event in changes.items():
            if any(event[k] != first[k] for k in ("request_id", "campaign_id", "booked_on", "booked_usd")):
                raise MktgError(f"{key} changed its contract details. Reconcile the original export.")
            if (day != first["booked_on"] and event["status"] == "booked") or (
                day != last and event["status"] == "cancelled"
            ):
                raise MktgError(f"{key} has an invalid booking history")
        latest[first["request_id"]] = changes[last]
        updates += len(changes)
    return requests, latest, updates


def _classify(request, booking, brief, through):
    campaign = brief["campaign_id"]
    source = request["source"]
    valid_source = source.lower() not in ("", "unknown", "(not set)", "null", "none")
    window = brief["window_days"]
    received = request["requested_on"]
    if (through - received).days < window:
        return "pending", 0, "Tracking", "Wait for the booking window to close."
    if not booking:
        return "open", 0, "Sales operations", "Verify the request reached the sales team."
    if booking["status"] == "cancelled":
        return "cancelled", 0, "Sales operations", "Check why the booking was cancelled."
    if (booking["booked_on"] - received).days > window:
        return "late", 0, "Sales operations", "Review separately from the agreed window."
    amount = booking["booked_usd"]
    if not request["campaign_id"] or not booking["campaign_id"]:
        return "held", amount, "Tracking", "Recover the missing campaign ID."
    if campaign != request["campaign_id"] or campaign != booking["campaign_id"]:
        return "held", amount, "Tracking", "Reconcile the form and CRM campaign IDs with the brief."
    if not valid_source:
        return "held", amount, "Tracking", "Verify the original source on the form."
    return "matched", amount, "Finance", "Confirm the booked amount against the contract."


def report(root, code, now):
    folder, brief, start, end, through = _brief(root, code, now)
    publication = _publication(root, brief, start, now)
    requests, bookings, updates = _records(root, folder, brief, start, end, through)
    rows = []
    for key, request in sorted(requests.items()):
        if request["is_test"]:
            continue
        booking = bookings.get(key, {})
        status, amount, owner, action = _classify(request, booking, brief, through)
        rows.append(
            {
                "request_id": key,
                "source": request["source"] or "unknown",
                "requested_on": str(request["requested_on"]),
                "request_campaign": request["campaign_id"],
                "booking_id": booking.get("booking_id", ""),
                "booking_campaign": booking.get("campaign_id", ""),
                "booked_on": str(booking.get("booked_on", "")),
                "latest_event": booking.get("status", ""),
                "status": status,
                "booked_cents": amount,
                "owner": owner,
                "next_step": action,
            }
        )
    counts = {
        s: sum(row["status"] == s for row in rows)
        for s in ("matched", "held", "open", "pending", "cancelled", "late")
    }
    booked = sum(row["booked_cents"] for row in rows)
    held = sum(row["booked_cents"] for row in rows if row["status"] == "held")
    incomplete = (through - end).days < brief["window_days"]
    status = (
        "provisional" if incomplete else "needs_review" if counts["held"] else "ready" if rows else "empty"
    )
    summary = dict(
        status=status,
        eligible=len(rows) - counts["pending"],
        booked=counts["matched"] + counts["held"],
        booked_cents=booked,
        matched_cents=booked - held,
        held_cents=held,
        tests_excluded=len(requests) - len(rows),
        duplicate_requests=brief["request_rows"] - len(requests),
        duplicate_events=brief["booking_rows"] - updates,
        **counts,
    )
    cfg = config(root)
    return {
        "workspace": cfg["name"],
        "fictional": cfg.get("fictional") is True,
        "brief": brief,
        "publication": publication,
        "summary": summary,
        "worklist": rows,
    }


def _handle(args, root, now, stdout, stdin):
    from . import campaign_output

    data = report(root, args.campaign_id, now)
    if args.out:
        campaign_output.save(root, args.out, data)
    if args.format == "json":
        print(json.dumps(data, ensure_ascii=False), file=stdout)
    else:
        print(campaign_output.text(data), file=stdout)
        if args.out:
            print(f"Open {args.out}/report.html in the workspace.", file=stdout)
    return 5 if args.require_ready and data["summary"]["status"] != "ready" else 0


def register(subparsers):
    parser = subparsers.add_parser("campaign", help="trace a published campaign to booked work")
    parser.add_argument("campaign_id", help="folder name under campaigns/")
    parser.add_argument("--out", help="new output directory under out/ for HTML, CSV and JSON")
    parser.add_argument(
        "--require-ready", action="store_true", help="exit 5 if pending, empty or under review"
    )
    parser.set_defaults(handler=_handle)
