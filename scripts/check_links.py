"""Verify public documentation paths and headings without fetching external sites."""
from __future__ import annotations

import argparse
from functools import lru_cache
from html.parser import HTMLParser
from pathlib import Path
import re
import subprocess
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://schaafd.github.io/todo_cli/"
ORIGINS = (
    "https://github.com/Schaafd/todo_cli/blob/codex/task-zen/",
    "https://github.com/Schaafd/todo_cli/blob/master/",
    "https://raw.githubusercontent.com/Schaafd/todo_cli/codex/task-zen/",
    "https://raw.githubusercontent.com/Schaafd/todo_cli/master/",
)


def visible(text):
    return re.sub(r"(?ms)^(?:~~~|```)[^\n]*\n.*?^(?:~~~|```)[ \t]*$", "", text)


@lru_cache(None)
def headings(doc):
    sections = set()
    for header in re.findall(r"(?m)^#{1,6}\s+(.+)", visible(doc.read_text(encoding="utf-8"))):
        slug = re.sub(r"[^\w -]", "", header.lower().strip()).replace(" ", "-")
        sections.add(slug)
    return sections


def target(doc, link):
    ref = urlsplit(link)
    if link.startswith(SITE):
        # The website builder checks HTML links and generated IDs separately.
        return None
    for prefix in ORIGINS:
        if link.startswith(prefix):
            return (ROOT / unquote(link[len(prefix):].split("#")[0])).resolve(), unquote(ref.fragment)
    if ref.scheme or ref.netloc:
        return None
    if not ref.path:
        return doc, unquote(ref.fragment)
    return (doc.parent / unquote(ref.path)).resolve(), unquote(ref.fragment)


class Sections(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.ids = set()
        self.feed(path.read_text(encoding="utf-8"))
        self.close()

    def handle_starttag(self, tag, attrs):
        if name := dict(attrs).get("id"):
            self.ids.add(name)


def check(site=None):
    paths = {ROOT / f for f in subprocess.check_output(
        ["git", "ls-files", "-z"], cwd=ROOT, text=True
    ).split("\0") if f}
    problems = set()
    count = 0
    pages = {}
    published = 0
    for doc in sorted(paths):
        if doc.suffix != ".md":
            continue
        for link in re.findall(r"\[[^]\n]*\]\(([^)\s]+)(?:\s+\"[^\"\n]*\")?\)", visible(doc.read_text(encoding="utf-8"))):
            if site and link.startswith(SITE):
                url = urlsplit(link[len(SITE):])
                page = (site / (unquote(url.path) or "index.html")).resolve()
                if not page.is_relative_to(site) or not page.is_file():
                    problems.add(f"{doc.relative_to(ROOT)} → {link}")
                elif url.fragment:
                    if page not in pages:
                        pages[page] = Sections(page).ids
                    if unquote(url.fragment) not in pages[page]:
                        problems.add(f"{doc.relative_to(ROOT)} → {link}")
                published += 1
            result = target(doc, link)
            if result is None:
                continue
            path, anchor = result
            count += 1
            if path not in paths or (
                anchor and path.suffix == ".md" and anchor not in headings(path)
                and not path.is_relative_to(ROOT / "guide/content")
            ):
                problems.add(f"{doc.relative_to(ROOT)} → {link}")
    if problems:
        raise SystemExit("Missing documentation links\n" + "\n".join(sorted(problems)))
    print(f"Verified {count} Markdown paths and references to public repository files.")
    if site:
        print(f"Verified {published} references to live guide paths against the built edition.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site", action="store_true")
    check((ROOT / "dist/task-zen-guide").resolve() if parser.parse_args().site else None)
