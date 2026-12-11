# A content campaign review for a client

**Wrenfield, 20 November 2026.** This fictional release helps dispatchers plan the first stop on a crew’s route. The owner needs two decisions at the weekly review. Can we announce the feature? Is there enough evidence to fund more distribution?

| Owner’s question | Evidence in the workspace | Decision |
|---|---|---|
| What will the audience see? | [First draft](../../examples/wrenfield/drafts/launch-first.md), [editor’s feedback](../../examples/wrenfield/brain/edits/E-0001-route-planning-launch-post.md), [approved launch copy](../../examples/wrenfield/queue/Q-0002-route-planning-launch-post.md) | Use version 2. The opening now describes the dispatcher's morning decision. The [feature page](../../examples/wrenfield/queue/Q-0001-route-planning-feature-page.md) limits its time-saving claim to one observed exercise. |
| Has it shipped? | The editor approved the page and post. The posts export contains one older post and zero linked to the launch item. | The product owner verifies the live landing page. The channel owner then checks the approved version, publishes, and records the permalink against Q-0002. Count the release as shipped when the receipt and posts export agree. |
| How far are we from the acquisition goal? | In the last full Monday–Sunday week, 9–15 November UTC, 10 of 26 recorded trials came through organic search or AI answers. The [goal](../../examples/wrenfield/goals.md) is 45 such trials per week by 15 January. | Use 10 as a baseline for weekly tracking. This week predates verified publication of the announcement. |
| Should we increase spend? | Across the full export, only 76 of 125 signups carry a campaign ID. The ad-spend export is 57 hours old against a 26-hour limit. | Hold the budget decision. Tracking refreshes spend and checks the missing campaign IDs. A claim about the extra trials caused by distribution would also need a comparison group. |

The [4 December follow-up](booked-work.md) continues the same fictional campaign after publication and reconciles booked work to the launch.

## Reproduce the readout

Install the [release wheel](https://github.com/erickdronski/marketing-engineering/releases/latest) in a virtual environment and run the following from an empty directory. The example uses a fixed clock and synthetic exports.

```sh
mktgkit init practice --example
mktgkit warehouse build -w practice
mktgkit queue list -w practice
mktgkit warehouse query "SELECT COUNT(*) AS recorded_posts, COUNT(CASE WHEN queue_id = 'Q-0002' THEN 1 END) AS launch_posts FROM posts" --require-fresh -w practice
mktgkit warehouse query "SELECT COUNT(*) AS trials, COUNT(CASE WHEN source IN ('organic','ai_answer') THEN 1 END) AS search_and_ai FROM signup_sources WHERE plan = 'trial' AND signed_up_at >= '2026-11-09' AND signed_up_at < '2026-11-16'" --require-fresh -w practice
mktgkit warehouse query "SELECT * FROM attribution_coverage" --require-fresh -w practice
```

The first query returns `1 | 0`, the second `26 | 10`, and the third `125 | 76 | 0.608`. Each also lists the source timestamps. The following check deliberately exits with code 5 so a reporting job can pause for a new spend export.

```sh
mktgkit warehouse freshness ad_spend --require-fresh -w practice
```

For a client handoff, replace the example’s dates, channel definitions, queue ID and target with the ones in the signed brief. Review the copy and delivery receipt with the channel owner. Agree with the business owner on the reporting window, the evidence that would change the budget decision, and who will collect it. [Engagement brief](engagement-brief.md) · [Handoff checklist](handoff.md)
