"""Validate the built pages and the independently navigable offline copy."""

import base64
import json
import re
import subprocess
import sys
import tempfile
from html.parser import HTMLParser
from io import BytesIO
from pathlib import Path
from urllib.parse import unquote, urlsplit
from zipfile import ZipFile

import imagesize

SITE = Path(__file__).resolve().parents[1] / "dist/task-zen-guide"
PREFIX = "Task Zen guide/"


def require(condition, problem):
    if not condition:
        raise ValueError(problem)


class Document(HTMLParser):
    def __init__(self, path, data):
        super().__init__()
        self.name = path
        self.ids = set()
        self.links = []
        self.mail_links = []
        self.references = set()
        self.pictures = {}
        self.tags = []
        self.feed(data.decode("utf-8"))
        self.close()
        for tag in ("title", "main", "h1"):
            require(self.tags.count(tag) == 1, f"{path}: expected one {tag}")
        require(self.references <= self.ids, f"{path}: missing label/control {self.references - self.ids}")

    def handle_starttag(self, tag, raw):
        attrs = dict(raw)
        self.tags.append(tag)
        if element_id := attrs.get("id"):
            require(element_id not in self.ids, f"{self.name}: duplicate ID {element_id}")
            self.ids.add(element_id)
        for key in ("aria-controls", "aria-labelledby", "aria-describedby"):
            self.references.update(attrs.get(key, "").split())
        if tag == "img":
            require({"alt", "width", "height"} <= attrs.keys(), f"{self.name}: image needs alt and dimensions")
            if Path(urlsplit(attrs["src"]).path).name not in {"zen.png", "TarnWide.jpg"}:
                require(attrs["alt"], f"{self.name}: screenshot without description")
                self.pictures[attrs["src"]] = int(attrs["width"]), int(attrs["height"])
        if tag in {"audio", "video"}:
            require(
                {"aria-label", "controls"} <= attrs.keys()
                and "autoplay" not in attrs
                and attrs.get("preload") == "none",
                f"{self.name}: inaccessible media",
            )
        if tag == "script":
            require("src" in attrs, f"{self.name}: use separate scripts")
        for key in ("href", "src", "poster", "data-file"):
            if key not in attrs:
                continue
            href = attrs[key]
            if self.name == "404.html" and href.startswith("https://schaafd.github.io/todo_cli/"):
                self.links.append(href.removeprefix("https://schaafd.github.io/todo_cli/") or "index.html")
            elif href.startswith("mailto:"):
                require(self.name == "support.html" and tag == "a" and key == "href", "Unexpected email link")
                self.mail_links.append(href)
            elif href.startswith("https://"):
                require(key == "href", f"{self.name}: unexpected external resource {href}")
            else:
                self.links.append(href)


def verify(files, *, online_files=None):
    offline = online_files is not None
    source = online_files if offline else files
    pages = {k: Document(k, data) for k, data in files.items() if k.endswith(".html")}
    # The app opens the GitHub support document. The online and offline handbook must agree with it.
    support = (SITE.parents[1] / "ios/TaskZenGuide/Support.md").read_text(encoding="utf-8")
    addresses = re.findall(r"\[([\w.+-]+@[\w.-]+\.[a-zA-Z]{2,})\]\(mailto:\1\)", support, re.ASCII)
    require(len(addresses) == 1, "Expected one visible support mailbox")
    require(pages["support.html"].mail_links == ["mailto:" + addresses[0]], "Check the support email link")
    sizes = {}
    for src, data in files.items():
        if src.endswith((".jpg", ".png")):
            sizes[src] = imagesize.get(BytesIO(data))
            require(min(sizes[src]) > 0, f"Invalid image dimensions for {src}")
            require(data.endswith(b"IEND\xaeB`\x82" if src.endswith(".png") else b"\xff\xd9"), f"Truncated image {src}")
            if offline:
                require(data == source[src], f"Offline image differs from {src}")
    if sys.platform == "darwin" and not offline:
        # Also decode the actual images with ImageIO on the publishing runner.
        with tempfile.TemporaryDirectory() as decoded:
            subprocess.run(
                ["/usr/bin/sips", "--resampleWidth", "16", *(SITE / path for path in sizes), "--out", decoded],
                check=True,
                stdout=subprocess.DEVNULL,
            )
            for src in sizes:
                require(imagesize.get(Path(decoded) / Path(src).name)[0] == 16, f"Cannot decode {src}")
    for page in pages.values():
        for src, expected in page.pictures.items():
            require(sizes.get(src) == expected, f"{page.name}: check the size and layout of {src}")
    require("index.html" in pages and "privacy.html" in pages, "Missing home page or policy")
    require(("task-zen-guide.zip" in files) != offline, "Offline download in the wrong bundle")
    reachable = {"index.html", "404.html"} & pages.keys()
    queue = list(reachable)
    css = files["assets/style.css"]
    fonts = re.findall(r"url\(['\"]?(fonts/[a-z-]+\.woff2)['\"]?\)", source["assets/style.css"].decode())
    require(len(set(fonts)) == 3, "Expected all three Field Guide fonts")
    for font in fonts:
        face = "assets/" + font
        license_path = face.removesuffix(".woff2") + "-license.txt"
        require(b"SIL OPEN FONT LICENSE" in files.get(license_path, b""), f"Missing license: {font}")
        reachable.add(license_path)
        if offline:
            require(b"data:font/woff2;base64," + base64.b64encode(source[face]) in css, f"Missing offline font: {face}")
        else:
            require(files.get(face, b"").startswith(b"wOF2"), f"Missing or invalid web font: {font}")
            reachable.add(face)
    while queue:
        page = pages[queue.pop()]
        for href in page.links:
            dest = urlsplit(href)
            name = unquote(dest.path) or page.name
            require(not dest.scheme and not dest.netloc and name in files, f"{page.name}: missing {href!r}")
            if dest.fragment:
                require(
                    name in pages and unquote(dest.fragment) in pages[name].ids, f"{page.name}: missing section {href}"
                )
            if name in pages and name not in reachable:
                queue.append(name)
            reachable.add(name)
    extra = set(files) - reachable - {"404.html", "sitemap.xml"}
    require(not extra, f"Unlinked or unexpected files: {sorted(extra)}")
    raw = files["assets/search.js"].decode()
    entries = json.loads(raw.removeprefix("window.guideIndex=").removesuffix(";\n"))
    links = {entry[0] for entry in entries}
    expected = set(pages) - {"index.html", "404.html"}
    require(len(links) == len(entries) and expected <= links, "Duplicate search links or unindexed guide")
    for path, heading, group, body in entries:
        name, _, section = path.partition("#")
        require(
            name in expected and (not section or section in pages[name].ids),
            f"Search points to a missing section: {path}",
        )
        require(heading and group and body, f"Incomplete index entry: {path}")
    # An example archive must contain only distributable assets, never an
    # Xcode output, a review packet, a temporary key or a personal path.
    for name, data in files.items():
        require(
            data
            and re.fullmatch(
                r"(?:404|[a-z-]+)\.html|assets/[a-z]+\.(css|js)|assets/fonts/[a-z-]+(\.woff2|-license\.txt)|"
                r"media/[\w-]+\.(jpg|png|mp4|m4a|wav)|"
                r"samples/Daytrip(-steps|-planner)?\.(txt|json|csv|md|ics)|task-zen-guide\.zip|sitemap\.xml",
                name,
            ),
            f"Unexpected or empty artifact: {name}",
        )
        if not name.startswith("media/") and not name.endswith(".zip"):
            for forbidden in (
                b"/Users/",
                b"file:///",
                b"-----BEGIN PRIVATE KEY",
                b"ASC_PRIVATE_KEY",
                b"appstoreconnect.apple.com/",
                b"github_pat_",
            ):
                require(forbidden not in data, f"{name}: non-public reference")
    print(
        f"Verified {len(pages)} pages, {sum(len(p.links) for p in pages.values())} references "
        f"and {len(links)} search destinations ({'offline' if offline else 'online'})."
    )


if __name__ == "__main__":
    paths = list(SITE.rglob("*"))
    require(not any(p.is_symlink() for p in paths), "No symlinks allowed in the website")
    live = {p.relative_to(SITE).as_posix(): p.read_bytes() for p in paths if p.is_file()}
    verify(live)
    with ZipFile(SITE / "task-zen-guide.zip") as archive:
        require(
            all(name.startswith(PREFIX) and ".." not in name for name in archive.namelist()),
            "Unexpected archive layout",
        )
        packaged = {name.removeprefix(PREFIX): archive.read(name) for name in archive.namelist()}
        expected = {k for k in live if not k.endswith((".woff2", ".zip"))} - {"404.html", "sitemap.xml"}
        require(set(packaged) == expected, "Missing offline assets")
        verify(packaged, online_files=live)
