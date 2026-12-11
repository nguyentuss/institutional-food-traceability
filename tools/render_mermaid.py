"""Render each Mermaid block of the documents, to make sure that each one parses."""

import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PUPPETEER = ROOT / "tools" / "puppeteer.json"
OPEN = re.compile(r"^```mermaid\s*$")
CLOSE = re.compile(r"^```\s*$")


def mermaid_blocks(path: Path) -> list[tuple[int, str]]:
    """Each Mermaid block of a Markdown file as (line number, source)."""
    blocks: list[tuple[int, str]] = []
    start = 0
    lines: list[str] = []
    in_block = False
    in_other = False
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if in_block:
            if CLOSE.match(line):
                blocks.append((start, "\n".join(lines)))
                in_block = False
            else:
                lines.append(line)
        elif in_other:
            in_other = not CLOSE.match(line)
        elif OPEN.match(line):
            in_block = True
            start = number
            lines = []
        elif line.startswith("```"):
            in_other = True
    return blocks


def _documents() -> list[Path]:
    return [ROOT / "README.md", *sorted((ROOT / "docs").rglob("*.md"))]


def main(argv: list[str] | None = None) -> int:
    """Renders each block of README.md and docs/**/*.md to SVG in a temporary folder.
    Runs `npx -y @mermaid-js/mermaid-cli -p tools/puppeteer.json -i <in> -o <out>`.
    Prints the file and the line of each block that fails, and returns 1 for one or more failures."""
    paths = [Path(a) for a in (argv if argv is not None else sys.argv[1:])] or _documents()
    failures = 0
    total = 0
    with tempfile.TemporaryDirectory() as tmp:
        for path in paths:
            for line, source in mermaid_blocks(path):
                total += 1
                src = Path(tmp) / f"block{total}.mmd"
                out = Path(tmp) / f"block{total}.svg"
                src.write_text(source, encoding="utf-8")
                result = subprocess.run(  # noqa: S603
                    [  # noqa: S607
                        "npx",
                        "-y",
                        "@mermaid-js/mermaid-cli",
                        "-p",
                        str(PUPPETEER),
                        "-i",
                        str(src),
                        "-o",
                        str(out),
                    ],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                if result.returncode != 0:
                    failures += 1
                    print(f"FAIL {path}:{line}")
                    print(result.stderr.strip())
    print(f"{total - failures} of {total} diagrams rendered")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
