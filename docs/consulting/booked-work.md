# From a launch brief to booked work

**Wrenfield · 4 December 2026 · Fictional client and records**

The owner asks how much onboarding work the team can trace to its route-planning launch. Sales has **$3,499.95** in active bookings from six eligible requests. Two contracts worth **$2,149.95** have matching evidence. Keep **$1,350.00** separate until Tracking verifies two records.

## Run the handoff

Install the [release wheel](https://github.com/erickdronski/marketing-engineering/releases/latest) in a Python 3.9+ virtual environment. Start in a new directory. Everything runs locally.

```sh
mktgkit init closeout --example --after-launch
mktgkit campaign routes-nov -w closeout --out out/review
```

Open `closeout/out/review/report.html` for the client meeting. Give `worklist.csv` to the owners. Keep `report.json` as the machine-readable record of the inputs, totals and evidence. Each output contains the same review. Repeating the same command is safe. Choose a new directory when the data changes.

## Follow the evidence

1. **Client brief.** The [release plan](../../examples/wrenfield/batches/B-001-routes-release.md) asks a dispatcher to compare the route with the jobs on their board. The [measurement brief](../../examples/wrenfield/campaigns/routes-nov/brief.json) assigns the campaign ID `routes-nov` to the tagged link, copy version, reporting dates and export counts.
2. **Creative review.** Follow the [first draft](../../examples/wrenfield/drafts/launch-first.md), [editor’s feedback](../../examples/wrenfield/brain/edits/E-0001-route-planning-launch-post.md) and [approved second version](../../examples/wrenfield/queue/Q-0002-route-planning-launch-post.md). The [initial review](content-campaign-review.md) occurred before the announcement.
3. **Publication.** The follow-up starts from that same workspace. It records a fictional page receipt at 16:00 UTC on 20 November and a post receipt an hour later. No external action occurs. The report requires an exact approval, intact review history, valid dependencies and one matching post in the current export. Check the copy, live destination and campaign tag against the actual post before using client data. A local receipt is an operator record.
4. **Sales.** [Eight request rows](../../examples/wrenfield/campaigns/routes-nov/requests.csv) contain a repeat delivery of R2 and an employee test R6. [Seven booking events](../../examples/wrenfield/campaigns/routes-nov/bookings.csv) include one reschedule and one cancellation. The report counts each active contract once, using the original booking date. Here is the reconciliation.

| Request | Counted | Campaign treatment | Who does what next |
|---|---:|---|---|
| R1 | $1,250.00 | Matched once after a reschedule | Finance checks B1 against the contract. |
| R2 | $899.95 | Matched once after a repeated form submission | Finance checks B2. |
| R3 | $600.00 | Held because the source is missing | Tracking checks the original form. |
| R4 | $750.00 | Held because the CRM says `autumn` | Tracking checks both exports against the landing link. |
| R5 | $0.00 | No booking in the window | Sales operations checks routing. |
| R7 | $0.00 | Cancelled before the cutoff | Sales operations records why it fell through. |

The denominator covers requests to the offer in this export. It includes unresolved sources and cancellations. Report matched bookings separately from all active bookings. Signed contract value, collections, recognized revenue and incremental sales answer different questions. This exercise measures the first. It gives no basis for a return-on-ad-spend claim.

## Use your own exports

Start in a blank client workspace. Agree on a single offer with one contract per request. Use a de-identified form export covering the entire cohort, including untagged requests. Export the contract history for those request IDs through a completed UTC day. Keep all files in the client’s controlled storage. Exclude names, contact details, credentials and private notes.

- **Brief.** Copy the three files under [campaigns/routes-nov](../../examples/wrenfield/campaigns/routes-nov) into `campaigns/YOUR-ID`. Replace every example row. The folder, `campaign_id` and single `utm_id` parameter on the HTTPS landing URL must agree exactly. Put the complete tagged URL in the copy as a separate word before review, with no trailing punctuation. The post must belong to the stated batch and version. Use a reviewed `publish_post` item and [record delivery](../review-queue.md). Update the [posts export and load log](../warehouse.md) with the same queue ID, URL, channel and UTC time. The command reads current exports directly.
- **Period.** Use YYYY-MM-DD. Select requests from `start` through `end` inclusive, beginning the day after publication or later. Set `through` to the last complete day covered by both exports. Include bookings made on the request day through `window_days` days later, inclusive. The window may be 0 to 365 days. Recent requests remain pending until the window closes. Cancellations through the cutoff remove value even after the original window.
- **Counts.** Record independent raw export totals in `request_rows` and `booking_rows` before any filtering, including repeats and tests. Ask the client to confirm source completeness. Row counts alone cannot identify every omitted record.
- **Requests.** Use stable, case-sensitive IDs. Copy the link’s campaign ID into the form alongside the original source code. Set `is_test` to `true` or `false`. Blank campaign IDs and missing sources keep an active booking out of the matched total. Use short codes starting with a letter or digit and containing only letters, digits, dots, hyphens or underscores.
- **Bookings.** Preserve `request_id`, `booking_id`, `campaign_id`, `booked_on` and `booked_usd` for each contract. Start with a `booked` row whose update date equals the booking date. Use a later `updated_on` for each `rescheduled` or terminal `cancelled` event. This format accepts one distinct event per contract per UTC day and one booking ID per request. Supply unsigned USD amounts with at most two decimal places. JSON and CSV report integer cents.
- **Exceptions.** Conflicting duplicates, an unmatched request, unclear booking history or an unexpected row count stop the report. Resolve these with Sales operations before rerunning. For multiple contracts per lead, same-day event sequences or contract amendments, agree on a different data model before using this calculation.

## Rehearse a hold

```sh
mktgkit campaign routes-nov -w closeout --format json --require-ready
```

The example intentionally exits with code 5 and status `needs_review`. In a **disposable fictional copy**, simulate finding the original records. Set R3’s source to `linkedin` and correct B4’s campaign ID to `routes-nov`. Run the same command again. The total stays $3,499.95, the held balance falls to zero and the status becomes `ready`. For a real client, correct the source system only after confirming the evidence and then export fresh files.

Without `--require-ready`, a valid report returns 0 even if it identifies exceptions. With that flag, `needs_review`, `provisional` and `empty` return 5. Invalid evidence returns a separate error. Treat the status as a check on this export and its declared period. It grants no publication or budget authority.
