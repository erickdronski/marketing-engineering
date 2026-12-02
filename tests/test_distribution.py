import argparse
import ast
import contextlib
import io
import re
import shlex
import tempfile
import unittest
from pathlib import Path

from mktgkit import __version__, cli
from tools.render_system_map import drawing

ROOT = Path(__file__).resolve().parents[1]


def command_problems(text):
    """Documented mktgkit commands in shell blocks that the real parser rejects."""
    problems = []
    for block in re.findall(r"```(?:sh|bash|shell|console)\n(.*?)```", text, re.DOTALL):
        for line in re.sub(r"\\\n\s*", " ", block).splitlines():
            line = line.strip()
            for prefix in ("python3 -m mktgkit ", "python -m mktgkit ", "py -m mktgkit ", "mktgkit "):
                if not line.startswith(prefix):
                    continue
                # Shell operators inside a quoted SQL query are part of the argument.
                argv = []
                for arg in shlex.split(line[len(prefix) :], comments=True):
                    if arg in ("|", "<", ">", "&&"):
                        break
                    argv.append(arg)
                sink = io.StringIO()
                try:
                    with contextlib.redirect_stderr(sink), contextlib.redirect_stdout(sink):
                        common = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
                        cli._common(common)
                        _, rest = common.parse_known_args(argv)
                        cli.build_parser().parse_args(rest)
                except SystemExit as stop:
                    if stop.code:
                        problems.append(line)
                break
    return problems


class DistributionTests(unittest.TestCase):
    def test_python39_syntax_and_versions(self):
        self.assertIn(f'version = "{__version__}"', (ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        for name in ("mktgkit", "tests", "tools", "recipes"):
            for path in (ROOT / name).rglob("*.py"):
                ast.parse(path.read_text(encoding="utf-8"), filename=str(path), feature_version=(3, 9))

    def test_demo_is_reproducible_and_readme_quotes_it(self):
        outputs = []
        for _ in range(2):
            out, err = io.StringIO(), io.StringIO()
            self.assertEqual(cli.main(["demo"], stdout=out, stderr=err), 0, err.getvalue())
            outputs.append(out.getvalue())
        self.assertEqual(outputs[0], outputs[1])
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for excerpt in re.findall(r"\x60{3}text\n(.*?)\n\x60{3}", readme, flags=re.DOTALL):
            self.assertIn(excerpt, outputs[0])
        self.assertIn("Allowed Q-0004", outputs[0])

    def test_documented_commands_parse(self):
        # A flag renamed in the CLI but not in the docs costs a reader a failed run.
        self.assertEqual(
            command_problems("```sh\nmktgkit queue approve Q-0001 --bogus\n```\n"),
            ["mktgkit queue approve Q-0001 --bogus"],
        )
        docs = [
            ROOT / "README.md",
            ROOT / "CONTRIBUTING.md",
            *(ROOT / "docs").rglob("*.md"),
            *(ROOT / "recipes").rglob("*.md"),
            *(ROOT / "examples").rglob("README.md"),
        ]
        found = {
            str(d.relative_to(ROOT)): command_problems(d.read_text(encoding="utf-8"))
            for d in docs
            if d.exists()
        }
        self.assertEqual({k: v for k, v in found.items() if v}, {})

    def test_consultant_readout_matches_documented_commands(self):
        guide = (ROOT / "docs/consulting/content-campaign-review.md").read_text(encoding="utf-8")
        lines = [line for line in guide.splitlines() if line.startswith("mktgkit ")]
        with tempfile.TemporaryDirectory() as temp:
            workspace = str(Path(temp) / "practice")
            results = []
            for line in lines:
                args = [workspace if arg == "practice" else arg for arg in shlex.split(line)[1:]]
                out, err = io.StringIO(), io.StringIO()
                code = cli.main(args, stdout=out, stderr=err)
                result = out.getvalue()
                if args[:2] == ["warehouse", "freshness"]:
                    self.assertEqual(code, 5, line)
                    self.assertIn("STALE", result)
                else:
                    self.assertEqual(code, 0, err.getvalue())
                if args[:2] == ["warehouse", "query"]:
                    results.append(result.splitlines()[1])
            self.assertEqual(results, ["1 | 0", "26 | 10", "125 | 76 | 0.608"])
            for row in results:
                self.assertIn(f"`{row}`", guide)

    def test_documentation_assets_and_links(self):
        for mode in ["light", "dark"]:
            self.assertEqual(
                (ROOT / "assets" / f"system-map-{mode}.svg").read_text(encoding="utf-8"),
                drawing(mode == "dark"),
            )
        for doc in [ROOT / "README.md", *(ROOT / "docs").rglob("*.md")]:
            for link in re.findall(r"\[[^\]\n]+\]\(([^) ]+)\)", doc.read_text(encoding="utf-8")):
                if link.startswith(("https://", "http://", "#", "mailto:")):
                    continue
                self.assertTrue((doc.parent / link.split("#")[0]).exists(), f"{doc.name}: {link}")

    def test_seeded_queue_is_generated_by_real_commands(self):
        from tools.build_example import build

        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "new"
            build(target)
            for sub in ("queue", "log", "brain/edits", "drafts"):
                installed = sorted(p.relative_to(target) for p in (target / sub).rglob("*") if p.is_file())
                committed = sorted(
                    p.relative_to(ROOT / "examples/wrenfield")
                    for p in (ROOT / "examples/wrenfield" / sub).rglob("*")
                    if p.is_file()
                )
                self.assertEqual(installed, committed)
                for path in installed:
                    self.assertEqual(
                        (target / path).read_text(encoding="utf-8"),
                        (ROOT / "examples/wrenfield" / path).read_text(encoding="utf-8"),
                    )
