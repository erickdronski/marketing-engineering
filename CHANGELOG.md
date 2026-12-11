# Changelog

## 0.2.0

- Follow the same Wrenfield release through a fictional post-launch booking review. `mktgkit init closeout --example --after-launch` prepares the follow-up. `mktgkit campaign routes-nov -w closeout --out out/review` writes a portable HTML report, operator CSV and JSON evidence.
- Verify campaign IDs, copy approval, publication receipts and booking history before attributing contract value. Use `--require-ready` to pause automation for unresolved attribution, incomplete windows and empty cohorts.
- A recorded incident on an upstream page now holds dependent posts. Check the board and `hold_reason` in queue JSON.
- Whitespace-only campaign IDs count as missing. Spend without a usable ID stops a rebuild and preserves the prior snapshot. Rebuild any older snapshot flagged by the toolkit.

## 0.1.2

A worked content campaign review connects the approved copy with its publication record, weekly trial signups and a budget decision. Rebuild an existing warehouse to gain the `signup_sources` view. Client files and existing custom definitions stay intact. Draft checks now cover hyphenated units such as “38-minute” and recognize more forms of actionable editor feedback.

## 0.1.1

The warehouse now reconciles each snapshot against the row count in its newest source load. A partial export cannot replace a valid database. Workspace checks flag pending CSV mismatches, and queries and MCP tools also catch mismatches in databases built by earlier versions. Historical loads and correctly recorded empty exports remain supported.

## 0.1.0

Initial toolkit and consultant field guide. Includes a blank client workspace, the fictional Wrenfield engagement, versioned draft reviews, claim sign-offs, action permissions, a read-only SQLite warehouse and MCP server, and an offline lead-handoff recipe.
