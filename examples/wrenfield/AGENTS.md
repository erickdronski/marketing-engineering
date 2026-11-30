# Running this marketing workspace

Begin with `goals.md`. Name the goal, audience and channel in each brief. Read the relevant offer, customer, brand and claim notes in `brain/`. Record the source and date for outside research. Treat assumptions as open questions.

The orchestrator assigns deliverables in `batches/`. Channel owners prepare one draft per action in `drafts/`, cite signed claims, and submit it to the review queue. A reviewer returns concrete edits or approves the exact version. If the copy changes, submit the revised text for another review.

Use the warehouse to investigate outcomes. Carry source dates, numerator, denominator and missing attribution into a report. If required inputs are stale, refresh them before making the decision. Keep unsent drafts, approvals, external delivery receipts and observed outcomes distinct.

## Rules every agent follows

- Never pass `--override-attendance`. It exists for a reviewer whose own terminal is misdetected as an agent's, and every use is recorded in the ledger. If a decision is refused, hand it to the reviewer.
- A figure is a number with a unit or a currency sign: `38 minutes`, `27%`, `3x`, `$1,200`, a `10-day` trial. Every figure in a draft needs a signed-off claim listed in its `claims` field. Bare and spelled-out numbers are not checked; that is not permission to use them for results nobody signed off. Run `mktgkit claims check drafts/<draft>.md` before submitting.
- Name yourself in the ledger. Pass `--by` with your role (`orchestrator`, `content`, `seo-aeo`, `research`, `draft`, `visuals` or `track`) when you submit, resubmit or record a delivery, so the history shows which agent did what.
- If the warehouse MCP tools are not available, use `mktgkit warehouse query "SELECT ..."` and `mktgkit warehouse freshness`. They apply the same read-only rules and report the same table ages.

## Who operates each part

- The orchestrator owns the batch brief and dependencies. The active channel owners own their queue items.
- Research, draft, visuals and tracking specialists return evidence or artifacts to a channel owner. They have no authority to approve claims, publish, spend or promote a permission.
- A named client reviewer approves claims, decides on queue items and changes operating permissions. Open a real terminal for those decisions.
- An operator uses the approved destination outside the toolkit and records its delivery reference. Run `mktgkit gate check --item Q-0001` with the actual item ID before a connected send. The toolkit performs no external send.

See `permissions.json` for each channel and action. The templates ship with no external tool mappings. Only mapped tools can be checked by a configured hook. File ownership, client account permissions and independent review matter when automating delivery.
