"""Render the same reconciliation as a terminal summary and a portable handoff."""

import csv
import io
import json
from html import escape

from .errors import MktgError
from .workspace import atomic_write, scoped

FIELDS = (
    "request_id",
    "source",
    "requested_on",
    "request_campaign",
    "booking_id",
    "booking_campaign",
    "booked_on",
    "latest_event",
    "status",
    "booked_cents",
    "owner",
    "next_step",
)
DECISIONS = {
    "needs_review": "Hold attribution for flagged bookings. Tracking should check the original exports.",
    "provisional": "The cohort is still open. Wait for the full booking window before comparing totals.",
    "empty": "No eligible requests. Check the form and the selected dates.",
    "ready": "Reconcile matched bookings to contracts before making a budget decision.",
}
LIMIT = "Booked contract value in USD. Collections, recognized revenue and incremental lift require separate evidence."


def usd(cents):
    return f"${cents // 100:,}.{cents % 100:02}"


def text(data):
    b, s, p = data["brief"], data["summary"], data["publication"]
    return "\n".join(
        [
            f"{data['workspace']} · {b['campaign_id']} · {s['status']}",
            f"{b['batch']} → {p['item']} v{p['version']} → {p['url']}",
            f"{s['booked']} booked / {s['eligible']} mature requests · {usd(s['booked_cents'])} booked",
            f"{usd(s['matched_cents'])} matched to campaign · {usd(s['held_cents'])} held for review",
            DECISIONS[s["status"]],
            *[
                f"{row['request_id']} · {row['owner']} · {row['next_step']}"
                for row in data["worklist"]
                if row["status"] != "matched"
            ],
            LIMIT,
        ]
    )


def _html(data):
    b, s, p = data["brief"], data["summary"], data["publication"]
    cards = "".join(
        f"<div><span>{name}</span><strong>{usd(s[key + '_cents'])}</strong></div>"
        for key, name in (
            ("booked", "Active bookings"),
            ("matched", "Campaign matched"),
            ("held", "Held for review"),
        )
    )
    rows = []
    for row in data["worklist"]:
        code = row["request_id"]
        amount = usd(row["booked_cents"])
        r = {key: escape(value or "—") for key, value in row.items() if key != "booked_cents"}
        rows.append(f"""<tr><th scope="row">{escape(code)}<small>{r["requested_on"]}</small></th>
<td>{r["source"]}<small>{r["request_campaign"]}</small></td>
<td>{r["booking_id"]} · {r["latest_event"]}<small>{r["booking_campaign"]} · {r["booked_on"]}</small></td>
<td>{amount}<small>{r["status"]}</small></td><td>{r["owner"]}<small>{r["next_step"]}</small></td></tr>""")
    label = "Fictional example" if data["fictional"] else "Campaign review"
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(data["workspace"])} · {escape(b["campaign_id"])}</title>
<style>
*{{box-sizing:border-box}} body{{font:1rem/1.5 system-ui;color:#17312d;margin:auto;max-width:67rem;padding:clamp(1rem,4vw,3rem);overflow-wrap:anywhere}}
header{{border-top:4px solid #136550;padding-top:1rem}}header span,small,span{{display:block;color:#465e59}}
h1{{font-size:clamp(1.6rem,4vw,2.6rem);line-height:1.1;max-width:32ch}}h2{{margin:2rem 0 .5rem;font-size:1.2rem}}
.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,14rem),1fr));gap:.6rem;margin-top:1.6rem}}
.cards div{{padding:1rem;background:#eef7f4}}strong{{font-size:1.6rem;font-variant-numeric:tabular-nums}}
aside{{border-left:3px solid #956415;padding:.5rem 1rem;margin:1.5rem 0;background:#fff7df}}
table{{border-collapse:collapse;width:100%;min-width:45rem;text-align:left}}th,td{{vertical-align:top;border-bottom:1px solid #b0c9c2;padding:.7rem .5rem}}
section{{overflow-x:auto}}small{{font-size:.92rem}}blockquote{{margin:1rem 0;font-size:1.15rem}}
@media print{{body{{padding:0;font-size:10pt}}table{{min-width:0;font-size:9pt}}small{{font-size:9pt}}tr{{break-inside:avoid}}}}
</style></head><body><main>
<header><span>{label} · {escape(data["workspace"])} · {escape(b["campaign_id"])}</span>
<h1>{escape(b["question"])}</h1>
<p>Requested {b["start"]} to {b["end"]} · {b["window_days"]}-day booking window · Through {b["through"]} UTC</p></header>
<div class="cards">{cards}</div>
<p>{s["booked"]} bookings from {s["eligible"]} mature requests. {s["matched"]} matched, {s["held"]} held. {LIMIT}</p>
<aside><b>{s["status"].replace("_", " ").capitalize()}</b> · {DECISIONS[s["status"]]}</aside>
<h2 id="work">Owner worklist</h2>
<section aria-labelledby="work" tabindex="0"><table><thead><tr>
<th scope="col">Request</th><th scope="col">Source / ID</th><th scope="col">Booking / ID</th>
<th scope="col">Counted</th><th scope="col">Owner and next step</th></tr></thead><tbody>{"".join(rows)}</tbody></table></section>
<p>{s["duplicate_requests"]} repeated request rows · {s["duplicate_events"]} repeated booking rows · {s["tests_excluded"]} test requests excluded</p>
<h2>Publication evidence</h2>
<p>{escape(b["batch"])} · {escape(p["item"])} v{p["version"]} · Approved {escape(p["approved_at"])}</p>
<blockquote>{escape(p["copy"])}</blockquote>
<small>Recorded live {escape(p["published_at"])} · {escape(p["url"])}<br>Landing page · {escape(b["landing_url"])}</small>
</main></body></html>
"""


def save(root, name, data):
    folder = scoped(root, name)
    if folder.relative_to(root).parts[:1] != ("out",) or folder.parent == root:
        raise MktgError("choose a report directory under out/, such as out/review")
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(data["worklist"])
    files = {
        "worklist.csv": stream.getvalue(),
        "report.json": json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        "report.html": _html(data),
    }
    if folder.exists() and (not folder.is_dir() or any(folder.iterdir())):
        if (
            folder.is_dir()
            and {p.name for p in folder.iterdir()} == set(files)
            and all(
                not (folder / key).is_symlink()
                and (folder / key).is_file()
                and (folder / key).read_bytes() == value.encode("utf-8")
                for key, value in files.items()
            )
        ):
            return
        raise MktgError("output already exists. Choose a new report directory.")
    for key, value in files.items():
        atomic_write(folder / key, value)
