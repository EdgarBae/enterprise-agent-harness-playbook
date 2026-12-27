"""Check that relative links and heading anchors in every Markdown file resolve.

Usage: python scripts/check_docs.py
Exit code 1 if any link is broken. Standard library only, no network access.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
FENCE = re.compile(r"^```.*?^```", re.MULTILINE | re.DOTALL)


def anchors(markdown: str) -> set[str]:
    """Return the anchors GitHub generates for the headings in a document."""
    found: set[str] = set()
    for heading in re.findall(r"^#{1,6} +(.+?) *$", FENCE.sub("", markdown), re.MULTILINE):
        text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading).lower()
        found.add(re.sub(r"[^\w\- ]", "", text).replace(" ", "-"))
    return found


def broken_links(path: Path) -> list[str]:
    """Return a message for each relative link in the file that does not resolve."""
    problems: list[str] = []
    for target in LINK.findall(FENCE.sub("", path.read_text(encoding="utf-8"))):
        if re.match(r"[a-z]+:", target):
            continue
        name, _, anchor = target.partition("#")
        destination = (path.parent / name).resolve() if name else path
        if not destination.exists():
            problems.append(f"{path.relative_to(ROOT)}: missing file {target}")
        elif anchor and anchor not in anchors(destination.read_text(encoding="utf-8")):
            problems.append(f"{path.relative_to(ROOT)}: missing heading {target}")
    return problems


def main() -> int:
    """Check every Markdown file in the repository."""
    files = [p for p in sorted(ROOT.rglob("*.md")) if ".git" not in p.relative_to(ROOT).parts]
    problems = [message for path in files for message in broken_links(path)]
    print("\n".join(problems) or f"All links resolve in {len(files)} Markdown files.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
