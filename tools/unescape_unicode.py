"""Replace literal unicode escapes in text files with the real characters."""

import argparse
import ast
import re
import sys
from pathlib import Path

ESCAPE = re.compile(r"(?<!\\)((?:\\u[0-9a-fA-F]{4})+)")
SUFFIXES = {".py", ".md", ".html", ".txt", ".toml", ".yml", ".yaml"}
SKIP_DIRS = {".git", ".venv", "node_modules", "migrations", "staticfiles"}
_UNIT = re.compile(r"\\u([0-9a-fA-F]{4})")
_KEEP = {0x22, 0x27, 0x5C}


def _keep_as_text(char: str) -> bool:
    """A control character, a quote, or a backslash can break a string literal."""
    return ord(char) in _KEEP or not char.isprintable()


def _convert_run(run: str) -> str:
    codes = [int(m, 16) for m in _UNIT.findall(run)]
    out: list[str] = []
    i = 0
    while i < len(codes):
        code = codes[i]
        if 0xD800 <= code < 0xDC00 and i + 1 < len(codes) and 0xDC00 <= codes[i + 1] < 0xE000:
            char = chr(0x10000 + ((code - 0xD800) << 10) + (codes[i + 1] - 0xDC00))
            width = 2
        else:
            char = chr(code)
            width = 1
        if (0xD800 <= code < 0xE000 and width == 1) or _keep_as_text(char):
            out.append(run[i * 6 : (i + width) * 6])
        else:
            out.append(char)
        i += width
    return "".join(out)


def unescape_text(text: str) -> str:
    """Replaces each run of escapes with its characters. Joins a surrogate pair into one character."""
    return ESCAPE.sub(lambda m: _convert_run(m.group(1)), text)


def _files(root: Path):
    if root.is_file():
        yield root
        return
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.suffix not in SUFFIXES:
            continue
        if SKIP_DIRS.intersection(path.relative_to(root).parts):
            continue
        yield path


def find_escapes(root: Path) -> list[tuple[Path, int, str]]:
    """Each hit as (file, line number, matched text)."""
    hits = []
    for path in _files(root):
        text = path.read_text(encoding="utf-8")
        for match in ESCAPE.finditer(text):
            run = match.group(1)
            if _convert_run(run) != run:
                hits.append((path, text.count("\n", 0, match.start()) + 1, run))
    return hits


def _write(path: Path) -> bool:
    old = path.read_text(encoding="utf-8")
    new = unescape_text(old)
    if new == old:
        return True
    if path.suffix == ".py":
        try:
            same = ast.dump(ast.parse(old)) == ast.dump(ast.parse(new))
        except SyntaxError:
            same = False
        if not same:
            print(f"{path}: the syntax tree changes, file left unchanged")
            return False
    path.write_text(new, encoding="utf-8")
    return True


def main(argv: list[str] | None = None) -> int:
    """`--check PATH` prints each hit and returns 1 for one or more hits.
    `--write PATH` rewrites the files and returns 0."""
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--check", metavar="PATH", type=Path)
    group.add_argument("--write", metavar="PATH", type=Path)
    args = parser.parse_args(argv)
    if args.check is not None:
        hits = find_escapes(args.check)
        for path, line, text in hits:
            print(f"{path}:{line}: {text}")
        return 1 if hits else 0
    ok = True
    for path in _files(args.write):
        ok = _write(path) and ok
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
