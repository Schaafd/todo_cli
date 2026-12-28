"""Build the standalone Task Zen handbook. Publish only dist/task-zen-guide/."""

import base64
import hashlib
import json
import re
import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import imagesize
import yaml
from jinja2 import Environment, FileSystemLoader, StrictUndefined
from markdown_it import MarkdownIt
from markupsafe import Markup

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
GUIDE = ROOT / "ios/TaskZenGuide"
MEDIA = HERE / "media"
DESTINATION = ROOT / "dist/task-zen-guide"
SITE = "https://schaafd.github.io/todo_cli/"
REPO = "https://github.com/Schaafd/todo_cli"
BLOB = f"{REPO}/blob/codex/task-zen/"
SCENES = {"TarnWide": "Stillwater", "GroveWide": "Cedar light", "TideWide": "Moon tide", "DuneWide": "Amber dunes"}
FONTS = ("dm-sans", "ibm-plex-mono", "newsreader")
# This is an explicit boundary. Device captures, store archives and working
# files in the rest of the checkout never go into the published artifact.
PUBLIC = {
    GUIDE / "images": {
        "Batch.jpg",
        "Focus.jpg",
        "Siri-Setup.png",
        "Reminder.jpg",
        "Review.jpg",
        "Soundscapes.jpg",
        "Week-Ahead.jpg",
        "Tidal-Drop.jpg",
        "Today.jpg",
        "With-motion.jpg",
        "Welcome.jpg",
        "Choose-free.jpg",
        "Task-effects.jpg",
        "Delete-preview.jpg",
        "Mac-Left.jpg",
        "Mac-Right.jpg",
        "Widget-Agenda.png",
        "Widget-Next.png",
        "Widget-Focus.png",
        "Widget-Launchpad.png",
        "Widget-Speak.png",
        "Widget-Activity.png",
        "Widget-iPad.png",
        "Widget-LockAgenda.png",
        "Widget-LockFocus.png",
        "Widget-LockSpeak.png",
        "Portals.mp4",
        "Reveal.mp4",
    },
    ROOT / "docs/images/task-zen": {
        "Duo-Inner-Board.jpg",
        "Duo-Inner-Projects.jpg",
        "Duo-Inner-Calm.jpg",
        "Duo-Inner-Terminal.png",
    },
    GUIDE / "examples": {"Daytrip.csv", "Daytrip.json"},
    HERE / "packs": {
        f"Preview-{name}.{extension}" for name in ("RainGate", "Alpenglow", "Eclipse") for extension in ("jpg", "m4a")
    },
    HERE / "samples": {"Daytrip.ics", "Daytrip.md", "Daytrip.txt", "Daytrip-steps.json", "Daytrip-planner.json"},
    MEDIA: {
        *(name + ".wav" for name in ("Check", "Bloom", "Drop", "Bowl", "Embers", "Blink", "Frost")),
        "Coast.m4a",
        "Satie.m4a",
        *(name + ".jpg" for name in SCENES),
    },
}
ASSETS = {
    folder / name: ("samples/" if name.startswith("Daytrip") else "media/") + name
    for folder, names in PUBLIC.items()
    for name in names
}
SOURCE_PAGES = {
    GUIDE / "Support.md": "support.html",
    GUIDE / "Privacy.md": "privacy.html",
    GUIDE / "README.md": "index.html",
}
LABELS = {
    "capture": "Quick add",
    "batch": "Multiple",
    "steps": "Subtasks",
    "zen": "Task Zen prompt",
    "query": "Task search",
    "sh": "Mac terminal",
    "folder": "Folder layout",
}
ENV = Environment(
    loader=FileSystemLoader(HERE / "templates"),
    autoescape=True,
    undefined=StrictUndefined,
    trim_blocks=True,
    lstrip_blocks=True,
    keep_trailing_newline=True,
)
MD = MarkdownIt("commonmark", {"html": False}).enable("table")


def slugify(text):
    text = text.lower().replace("’", "").replace("'", "").replace("&", " and ")
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


def resolve(source, value):
    """Make the same Markdown navigable on GitHub, Pages and from an offline zip."""
    if source == HERE / "content" / "support.md" and re.fullmatch(
        r"mailto:[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}", value, re.ASCII
    ):
        return value
    if value.startswith(("#", "https://")):
        return value
    url = urlsplit(value)
    if url.scheme or url.netloc or not url.path or url.path.startswith("/") or url.query:
        raise ValueError(f"{source.name}: invalid target {value}")
    path = (source.parent / url.path).resolve(strict=True)
    if path in ASSETS:
        href = ASSETS[path]
    elif path.parent == HERE / "content" and path.suffix == ".md":
        href = path.stem + ".html"
    elif path in SOURCE_PAGES:
        href = SOURCE_PAGES[path]
    else:
        href = BLOB + path.relative_to(ROOT).as_posix()
    return href + ("#" + url.fragment if url.fragment else "")


def render(template, **context):
    return Markup(ENV.get_template(template).render(**context))


@dataclass
class Section:
    title: str
    anchor: str
    text: list[str] = field(default_factory=list)
    body: str = ""


@dataclass
class Page:
    slug: str
    title: str
    group: str
    intro: str
    summary: str
    sections: list[Section]

    @property
    def file(self):
        return self.slug + ".html"

    def search_entries(self):
        yield [self.file, self.title, self.group, self.summary]
        for section in self.sections:
            yield [f"{self.file}#{section.anchor}", section.title, self.title, " ".join(section.text)]


def plain(token):
    return "".join(
        node.content or " " for node in token.children if node.type in {"text", "softbreak", "code_inline", "image"}
    ).strip()


def special_block(tokens, source):
    """Enhance ordinary Markdown images and standalone media links."""
    if len(tokens) != 3 or tokens[0].type != "paragraph_open":
        return None
    children = tokens[1].children
    if len(children) == 1 and (item := children[0]).type == "image":
        path = (source.parent / item.attrGet("src")).resolve(strict=True)
        width, height = imagesize.get(path)
        return render(
            "media.html",
            kind="image",
            href=ASSETS[path],
            label=item.content,
            caption=item.attrGet("title"),
            width=width,
            height=height,
        )
    if len(children) == 3 and children[0].type == "link_open" and children[-1].type == "link_close":
        href = children[0].attrGet("href")
        if href.startswith("media/"):
            return render(
                "media.html", kind="video" if href.endswith(".mp4") else "audio", href=href, label=plain(tokens[1])
            )
    return None


def article(path, group):
    src = path.read_text(encoding="utf-8")
    tokens = MD.parse(src)
    if tokens[0].type != "heading_open" or tokens[0].tag != "h1":
        raise ValueError(f"{path.name} must open with a title")
    title = plain(tokens[1])
    sections = [Section(title, "")]
    blocks = []
    for token in tokens[3:]:
        if token.type == "inline":
            for child in token.children:
                if child.type == "link_open":
                    child.attrSet("href", resolve(path, child.attrGet("href")))
        blocks.append(token)
        if token.level != 0 or token.nesting == 1:
            continue
        if blocks[0].type == "heading_open":
            heading = plain(blocks[1])
            if blocks[0].tag != "h2":
                raise ValueError(f"Use a level-two section in {path.name}: {heading}")
            sections.append(Section(heading, slugify(heading)))
        elif blocks[0].type == "fence":
            fence = blocks[0]
            code = fence.content.rstrip()
            sections[-1].text.append(code)
            sections[-1].body += str(
                render("example.html", label=LABELS[fence.info], copy=fence.info != "folder", code=code)
            )
        else:
            sections[-1].text.extend(plain(t) for t in blocks if t.type == "inline")
            custom = special_block(blocks, path)
            block_html = str(custom) if custom else MD.renderer.render(blocks, MD.options, {})
            if blocks[0].type == "table_open":
                block_html = f'<div class="table-wrap">{block_html}</div>'
            sections[-1].body += block_html
        blocks = []
    lead = sections.pop(0)
    if not sections or not lead.text or blocks:
        raise ValueError(f"Missing introduction, sections or unclosed block in {path.name}")
    return Page(path.stem.lower(), title, group, lead.body, lead.text[0], sections)


def copy_assets(out):
    for source, relative in sorted(ASSETS.items()):
        if source.is_symlink() or source != source.resolve(strict=True):
            raise ValueError(f"Unexpected asset path {source}")
        target = out / relative
        target.parent.mkdir(exist_ok=True)
        if target.suffix == ".ics":
            target.write_bytes(source.read_text(encoding="utf-8").replace("\n", "\r\n").encode())
        else:
            shutil.copyfile(source, target)
    shutil.copyfile(HERE / "static/zen.png", out / "media/zen.png")
    static = out / "assets"
    static.mkdir()
    (static / "fonts").mkdir()
    for family in FONTS:
        for suffix in (".woff2", "-license.txt"):
            file = Path("fonts") / (family + suffix)
            src = HERE / "static" / file
            if src != src.resolve(strict=True):
                raise ValueError(f"Unexpected font path {src}")
            shutil.copyfile(src, static / file)
    for name in ("style.css", "early.js", "rank.js", "guide.js"):
        shutil.copyfile(HERE / "static" / name, static / name)
    return static


def archive(out):
    # A relative site with bundled JS works on file:// too. Skip the download
    # link inside the zip so the extracted guide never references a missing file.
    with ZipFile(out / "task-zen-guide.zip", "w") as package:
        for path in sorted(out.rglob("*")):
            if path.is_dir() or path.suffix in {".zip", ".woff2"} or path.name in {"404.html", "sitemap.xml"}:
                continue
            data = path.read_bytes()
            if path.suffix == ".html":
                data = re.sub(rb"<!-- online -->.*?<!-- /online -->", b"", data, flags=re.DOTALL)
            elif path.name == "style.css":
                # Browsers can reject adjacent font files opened from disk.
                # Embed each face once in this stylesheet and keep its license.
                for family in FONTS:
                    font = f"fonts/{family}.woff2"
                    encoded = base64.b64encode((path.parent / font).read_bytes())
                    data = data.replace(font.encode(), b"data:font/woff2;base64," + encoded)
            name = path.relative_to(out).as_posix()
            entry = ZipInfo("Task Zen guide/" + name)
            entry.external_attr = 0o100644 << 16
            package.writestr(entry, data, compress_type=ZIP_DEFLATED)


def build(out):
    groups = yaml.safe_load((HERE / "catalog.yml").read_text(encoding="utf-8"))
    pages = [article(HERE / "content" / (slug + ".md"), group["title"]) for group in groups for slug in group["pages"]]
    if {p.slug for p in pages} != {p.stem for p in (HERE / "content").glob("*.md")}:
        raise ValueError("The guide catalog and content directory disagree")
    if len({p.slug for p in pages}) != len(pages):
        raise ValueError("Duplicate page in the guide catalog")
    topics = {key: entry for group in groups for key, entry in group["pages"].items()}
    for key, entry in topics.items():
        if not entry.get("label") or not entry.get("tip"):
            raise ValueError(f"Missing navigation label or short description for {key}")
    policy = article(GUIDE / "Privacy.md", "Support")
    index = [entry for page in [*pages, policy] for entry in page.search_entries()]
    static = copy_assets(out)
    (static / "search.js").write_text(
        "window.guideIndex=" + json.dumps(index, ensure_ascii=False) + ";\n", encoding="utf-8"
    )
    assets = {
        path.name: "assets/" + path.name + "?v=" + hashlib.sha256(path.read_bytes()).hexdigest()[:10]
        for path in static.iterdir()
        if path.is_file()
    }
    version = (HERE / "version.txt").read_text(encoding="utf-8").strip()
    if not re.fullmatch(r"[0-9]+[.][0-9]+(?:[.][0-9]+)?", version):
        raise ValueError("Set guide/version.txt to the released marketing version.")
    common = {
        "groups": groups,
        "topics": topics,
        "featured": ["start", "focus", "reminders"],
        "command_count": sum(
            section.body.count("<tr>") - section.body.count("<thead>")
            for page in pages
            if page.slug == "commands"
            for section in page.sections
        ),
        "pages": pages,
        "repo": REPO,
        "url": SITE,
        "scenes": SCENES,
        "assets": assets,
        "version": version,
        "source": BLOB,
    }

    def write(filename, template, **data):
        document = render(template, **common, **data)
        (out / filename).write_text(str(document), encoding="utf-8")

    write(
        "index.html",
        "home.html",
        slug="index",
        title="Task Zen Field Guide",
        summary="Learn how to plan your day with Task Zen on iPhone, iPad and Mac. Explore tasks, reminders, Focus and sync.",
    )
    for i, page in enumerate([*pages, policy]):
        write(
            page.file,
            "article.html",
            page=page,
            slug=page.slug,
            title=page.title,
            summary=page.summary,
            prev=pages[i - 1] if 0 < i < len(pages) else None,
            nxt=pages[i + 1] if i + 1 < len(pages) else None,
        )
    write("404.html", "404.html", slug="404", title="Page not found", summary="Find the Task Zen guide.")
    paths = [""] + [page.file for page in [*pages, policy]]
    (out / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"<url><loc>{SITE}{name}</loc></url>\n" for name in paths)
        + "</urlset>\n",
        encoding="utf-8",
    )
    archive(out)
    print(f"Built {len(pages)} guides, the privacy policy, {len(index)} search links and an offline copy.")


def main():
    DESTINATION.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=DESTINATION.parent) as tmp:
        out = Path(tmp) / "site"
        out.mkdir()
        build(out)
        if DESTINATION.is_symlink():
            raise ValueError("The guide destination cannot be a link")
        if DESTINATION.exists():
            marker = DESTINATION / "index.html"
            if not marker.is_file() or 'name="generator" content="Task Zen guide"' not in marker.read_text(
                encoding="utf-8"
            ):
                raise ValueError(f"Refusing to replace an unrecognized directory at {DESTINATION}")
            DESTINATION.rename(Path(tmp) / "previous")
        out.rename(DESTINATION)


if __name__ == "__main__":
    main()
