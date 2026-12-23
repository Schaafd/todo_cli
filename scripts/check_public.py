"""Check the staged tree and optional Python archives against the public file policy."""

from __future__ import annotations

import csv
from io import StringIO
import json
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import tarfile
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
FILES = {
    ".gitattributes", ".gitignore", ".pre-commit-config.yaml", ".python-version", ".github/actionlint.yaml",
    "CHANGELOG.md", "INSTALLATION.md", "LICENSE", "MANIFEST.in", "README.md", "WARP.md", "completion_setup.sh",
    "dev_pwa.py", "dev_webapp.py", "install.sh", "pyproject.toml", "uv.lock", "tests/fixtures/SharedPhrases.json",
    "guide/static/zen.png", "guide/version.txt", "src/todo_cli/web/static/manifest.json", "guide/catalog.yml",
}
ALLOWED = re.compile(
    r"\.github/workflows/(?:README\.md|(?:ci|pr-checks|terminal|task-zen-guide)\.yml)"
    r"|docs/(?:[\w -]+\.md|images/(?:task-zen/)?[\w-]+\.(?:jpg|png))"
    r"|scripts/[\w-]+\.py|tests/[\w./-]+\.(?:py|cjs)"
    r"|src/todo_cli/(?!macos/)[\w./-]+\.(?:py|md|html|js|css|tcss|yaml|png|svg)"
    r"|src/todo_cli/macos/Sounds/(?:Check|Drop|Bloom|Bowl|Embers|Frost|Blink|Brook|Rain|Satie)\.m4a"
    r"|guide/(?:build\.py|check\.py|search\.test\.cjs|content/[\w-]+\.md|templates/[\w-]+\.html)"
    r"|guide/static/(?:[\w-]+\.(?:js|css)|fonts/[\w-]+\.(?:woff2|txt))"
    r"|guide/samples/Daytrip(?:-steps|-planner)?\.(?:ics|json|txt|md)"
    r"|guide/media/(?:[A-Za-z]+Wide\.jpg|(?:Check|Drop|Bloom|Bowl|Embers|Frost|Blink)\.wav|(?:Coast|Satie)\.m4a)"
    r"|guide/packs/Preview-[\w-]+\.(?:jpg|m4a)"
    r"|ios/TaskZenGuide/(?:README|Support|Privacy|Sound|TestFlight|Audit)\.md"
    r"|ios/TaskZenGuide/(?:WhatToTest\.txt|examples/Daytrip\.(?:csv|json)|images/[\w-]+\.(?:jpg|png|mp4))"
)
CREDENTIAL = re.compile(
    rb"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----|github_pat_[A-Za-z0-9_]{30,}|gh[pousr]_[a-zA-Z0-9]{35,}|"
    rb"(?i:appstoreconnect\.apple\.com/teams/|AuthKey_[A-Z0-9]{10}\.p8|/Users/[a-zA-Z0-9_.-]+/)"
)
MAX_BYTES = 12 * 1024 * 1024


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def check_path(path):
    require(path in FILES or (ALLOWED.fullmatch(path) and not any(
        part.startswith(".") or part.endswith((".app", ".xcodeproj", ".xcworkspace", ".appex"))
        for part in path.removeprefix(".github/").split("/")
    )), f"Review file outside the public boundary: {path}")


def check_bytes(path, data):
    require(not CREDENTIAL.search(data), f"Review private content in {path}.")
    require(not data.startswith((b"PK\x03\x04", b"\xcf\xfa\xed\xfe", b"\xca\xfe\xba\xbe", b"SQLite format 3")),
            f"Unexpected archive, native binary or data store in {path}.")
    if path.startswith(".github/workflows/") and path.endswith(".yml"):
        require(not re.search(rb"(?i)self-hosted|pull_request_target|secrets\s*[.\[]|task-zen-apple", data),
                f"Only hosted public workflows are allowed: {path}")
        for action in re.findall(rb"(?m)^\s*(?:-\s*)?uses:\s*([^\s#]+)", data):
            require(re.fullmatch(rb"[\w./-]+@[0-9a-f]{40}", action), f"Pin action in {path}.")


def staged():
    raw = subprocess.check_output(["git", "ls-files", "--stage", "-z"], cwd=ROOT)
    files = {}
    with subprocess.Popen(["git", "cat-file", "--batch"], cwd=ROOT, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE) as process:
        try:
            for record in raw.split(b"\0"):
                if not record:
                    continue
                header, path = record.decode("utf-8").split("\t", 1)
                mode, oid, stage = header.split()
                require(mode in {"100644", "100755"} and stage == "0", f"Unexpected file mode or conflict: {path}")
                check_path(path)
                process.stdin.write((oid + "\n").encode())
                process.stdin.flush()
                actual, kind, size = process.stdout.readline().decode("ascii").split()
                require(actual == oid and kind == "blob" and int(size) <= MAX_BYTES, f"Check object: {path}")
                data = process.stdout.read(int(size))
                require(len(data) == int(size) and process.stdout.read(1) == b"\n", f"Incomplete object: {path}")
                check_bytes(path, data)
                files[path] = data
        finally:
            process.stdin.close()
    require(process.returncode == 0, "Cannot verify the staged tree.")
    return files


def samples(files):
    base = "ios/TaskZenGuide/"
    required = {base + name for name in ("README.md", "Support.md", "Privacy.md", "Sound.md", "WhatToTest.txt")}
    require(required <= files.keys() and "src/todo_cli/zen.py" in files, "Missing a shipped public URL or launcher.")
    group = [name for name in files if name.startswith(("guide/samples/", base + "examples/"))]
    require(len(group) == 7, "Review the guide download set.")
    for name in group:
        text = files[name].decode("utf-8").strip()
        require(text and "daytrip" in name.lower(), f"Unexpected sample: {name}")
        if name.endswith(".json"):
            require(json.loads(text), f"Empty sample: {name}")
        if name.endswith(".csv"):
            rows = list(csv.DictReader(StringIO(text)))
            require(len(rows) == 3 and all(r["project"] == "daytrip" and r["title"] for r in rows),
                    "The Daytrip CSV must import three named tasks.")
        if name.endswith(".ics"):
            require(text.startswith("BEGIN:VCALENDAR") and text.endswith("END:VCALENDAR"), "Invalid sample calendar.")


def archive_member(files, name, data, wheel):
    parts = PurePosixPath(name).parts
    require(not name.startswith("/") and ".." not in parts and "\\" not in name, "Unsafe Python archive path.")
    check_bytes(name, data)
    if wheel:
        if re.fullmatch(r"todo_cli-[\w.]+\.dist-info/(?:licenses/LICENSE|METADATA|WHEEL|RECORD|entry_points.txt|top_level.txt)", name):
            return
        path = "src/" + name
    else:
        require(re.fullmatch(r"todo_cli-[\w.]+", parts[0]), "Review the source distribution root.")
        path = "/".join(parts[1:])
        if path in {"PKG-INFO", "setup.cfg"} or re.fullmatch(
            r"src/todo_cli.egg-info/(?:PKG-INFO|SOURCES.txt|dependency_links.txt|entry_points.txt|requires.txt|top_level.txt)", path
        ):
            return
    require(files.get(path) == data, f"Unreviewed or stale file in Python distribution: {name}")


def check_archive(files, file):
    names = set()
    if file.suffix == ".whl":
        with ZipFile(file) as wheel:
            for item in wheel.infolist():
                require(not stat.S_ISLNK(item.external_attr >> 16) and item.file_size <= MAX_BYTES
                        and item.filename not in names, "Unexpected wheel entry.")
                names.add(item.filename)
                archive_member(files, item.filename, wheel.read(item), True)
    else:
        require(file.name.endswith(".tar.gz"), "Supply a Python wheel or source distribution.")
        with tarfile.open(file, "r:gz") as source:
            for item in source:
                if item.isdir():
                    continue
                require(item.isfile() and item.size <= MAX_BYTES and item.name not in names,
                        "Unexpected source distribution entry.")
                names.add(item.name)
                archive_member(files, item.name, source.extractfile(item).read(), False)
    require(any(name.endswith("todo_cli/zen.py") for name in names), "Missing shared command.")
    print(f"{file.name} contains {len(names)} verified files.")


if __name__ == "__main__":
    public = staged()
    samples(public)
    print(f"Verified {len(public)} staged files and seven practice downloads.")
    for archive in sys.argv[1:]:
        check_archive(public, Path(archive))
