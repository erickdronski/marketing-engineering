"""Replay a labeled fictional review using the same CLI that serves a client."""

import io
import json
import tempfile
from pathlib import Path

from . import scaffold
from .errors import MktgError


class _ReviewerTerminal(io.StringIO):
    def isatty(self):
        return True


def replay(stdout):
    from .cli import main

    print(
        "Wrenfield • fictional company and data. Both roles are simulated; no person or model took part.",
        file=stdout,
    )
    with tempfile.TemporaryDirectory(prefix="mktgkit-demo-") as temporary:
        root = scaffold.init(Path(temporary) / "wrenfield", example=True)

        def run(role, label, args, expected=0):
            out, err = io.StringIO(), io.StringIO()
            agent = role == "Agent"
            status = main(
                ["--workspace", str(root), *args],
                env={"AI_AGENT": "1"} if agent else {},
                stdin=io.StringIO() if agent else _ReviewerTerminal(),
                stdout=out,
                stderr=err,
            )
            if status != expected:
                raise MktgError(f"demo step {label!r} exited {status}: {err.getvalue() or out.getvalue()}")
            if label:
                print(f"{role} · {label}\n{(err.getvalue() or out.getvalue()).strip()}", file=stdout)
            return out.getvalue()

        run("Operator", "", ["warehouse", "build"])
        run("Operator", "Inspect the client workspace", ["check"])
        run("Agent", "Read the review queue", ["queue", "list"])
        run(
            "Agent",
            "Submit an unsupported savings figure",
            ["queue", "submit", "drafts/unsupported-savings.md", "--by", "writer-fixture"],
            1,
        )
        run("Agent", "Try a reviewer decision", ["queue", "approve", "Q-0004"], 3)
        run(
            "Reviewer",
            "Return vague feedback",
            ["queue", "send-back", "Q-0004", "--feedback", "Make it better", "--by", "avery-fixture"],
            1,
        )
        run(
            "Reviewer",
            "Return an actionable edit",
            [
                "queue",
                "send-back",
                "Q-0004",
                "--feedback",
                "Replace the opening with the dispatcher’s first check.",
                "--by",
                "avery-fixture",
            ],
        )
        run(
            "Agent",
            "Revise the crew tips",
            ["queue", "resubmit", "Q-0004", "drafts/crew-tips-revised.md", "--by", "writer-fixture"],
        )
        run("Reviewer", "Approve the revised text", ["queue", "approve", "Q-0004", "--by", "avery-fixture"])
        run("Operator", "Check this exact version", ["gate", "check", "--item", "Q-0004"])
        run(
            "Reviewer",
            "Request unattended publishing",
            ["gate", "promote", "--action", "publish_post", "--channel", "content", "--by", "avery-fixture"],
            1,
        )
        run(
            "Operator",
            "Measure campaign attribution",
            ["warehouse", "query", "SELECT * FROM attribution_coverage"],
        )
        graph = json.loads(run("Operator", "", ["brain", "graph", "--format", "json"]))
        print(
            f"Knowledge base · {len(graph['nodes'])} linked or recorded notes; {len(graph['edges'])} connections.",
            file=stdout,
        )
        root = scaffold.init(Path(temporary) / "closeout", example=True, after_launch=True)
        run(
            "Operator", "Reconcile the fictional launch to booked onboarding work", ["campaign", "routes-nov"]
        )
    return 0


def record_launch(root):
    """Advance only a new fictional workspace. Record local receipts without publishing."""
    from . import gate, queue
    from .workspace import config, parse_time

    for key, stamp, url in (
        ("Q-0001", "2026-11-20T16:00:00Z", "https://example.org/routes"),
        ("Q-0002", "2026-11-20T17:00:00Z", "https://example.org/posts/routes-nov"),
    ):
        gate.mark_live(root, queue.get(root, key), url, {"by": "operator-fixture"}, parse_time(stamp))

    seed = root / "warehouse/seed"
    with (seed / "posts.csv").open("a", encoding="utf-8") as stream:
        stream.write(
            "post-02,Q-0002,content,https://example.org/posts/routes-nov,2026-11-20T17:00:00Z,912,48\n"
        )
    with (seed / "load_log.csv").open("a", encoding="utf-8") as stream:
        stream.write("posts,2026-12-04T06:00:00Z,2,synthetic CSV\n")
    data = config(root)
    data["fictional"] = True
    data["now"] = "2026-12-04T09:00:00Z"
    (root / "mktgkit.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
