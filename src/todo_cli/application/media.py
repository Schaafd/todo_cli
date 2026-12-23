"""Opt-in task links and device-local photo and video references.

A shared task supplies no file path or launch command. Even an incoming,
well-formed attachment name needs a private record for this workspace and
task, the original file identity and a fresh user action before playback.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import threading
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

from .. import access
from ..domain import Todo
from ..safe_files import read_regular, require_directory, require_regular
from ..storage import Storage, write_text_atomic
from . import writing
from .task_set import TaskSet

KEY = "zenLocalMedia"
NAME = re.compile(r"[0-9A-F]{8}-(?:[0-9A-F]{4}-){3}[0-9A-F]{12}\.(?:jpg|mp4|mov|m4v)", re.I | re.ASCII)
PICTURES = {"jpg", "jpeg", "heic", "png", "webp", "gif"}
MOVIES = {"mp4", "m4v", "mov"}
LIMIT = 8


@dataclass(frozen=True)
class Media:
    kind: str
    caption: str
    target: str
    local: bool = False


def link(value: str) -> Media | None:
    if (not value or len(value.encode("utf-8")) > 4096 or "\\" in value or
            any(ch.isspace() or unicodedata.category(ch).startswith("C") for ch in value)):
        return None
    try:
        parts = urlsplit(value)
        host = parts.hostname or ""
        if (parts.scheme != "https" or parts.netloc.lower() not in (host, host + ":443")
                or not host.isascii() or len(host) > 253):
            return None
    except ValueError:
        return None
    labels = host.split(".")
    if (len(labels) < 2 or labels[-1] in {"local", "localhost", "internal", "lan", "home", "arpa", "onion"}
            or not re.fullmatch("[a-z]{2,63}", labels[-1])
            or any(not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label) for label in labels)):
        return None
    ext = Path(parts.path).suffix.lower()[1:]
    return Media("Image" if ext in PICTURES else "Video" if ext in MOVIES else "Link", host, value)


def items(task: Todo) -> list[Media]:
    result: list[Media] = []
    seen: set[str] = set()
    names = task.custom_fields.get(KEY, [])
    for filename in names[:LIMIT] if isinstance(names, list) else []:
        if isinstance(filename, str) and NAME.fullmatch(filename) and filename.lower() not in seen:
            seen.add(filename.lower())
            kind = "Photo" if filename.lower().endswith(".jpg") else "Video"
            result.append(Media(kind, "Device only", filename, True))
    count = 0
    for match in re.finditer(r"""(?<![\w:/])https://[^\s<>"']+""", (task.description or "")[:65536], flags=re.I):
        text = match.group().rstrip(".,;:!?")
        for start, end in (("(", ")"), ("[", "]"), ("{", "}")):
            suffix = min(len(text) - len(text.rstrip(end)), max(0, text.count(end) - text.count(start)))
            if suffix:
                text = text[:-suffix]
        entry = link(text)
        if entry and text not in seen:
            result.append(entry)
            seen.add(text)
            count += 1
            if count == 12:
                break
    return result


def _path(store: Storage, name: str) -> Path:
    if not NAME.fullmatch(name):
        raise ValueError("Invalid attachment.")
    root = access.profile_home(Path(store.config.data_dir)) / "MediaReferences"
    require_directory(root)
    root.mkdir(mode=0o700, exist_ok=True)
    if access.in_icloud(root) or (os.name == "posix" and
                                   (root.stat().st_uid != os.geteuid() or root.stat().st_mode & 0o077)):
        raise ValueError("Set a private local media folder.")
    return root / (name + ".json")


def _identity(file: Path) -> list[int]:
    if (not file.is_absolute() or len(str(file).encode()) > 4096
            or any(unicodedata.category(c).startswith("C") for c in str(file))):
        raise ValueError("Choose an ordinary local media file.")
    ext = file.suffix.lower()[1:]
    image = ext in {"jpg", "jpeg"}
    before = require_regular(file)
    if not before or not (image or ext in MOVIES) or not 0 < before.st_size <= (24 if image else 100) * 1024**2:
        raise ValueError("Choose a JPEG up to 24 MB or an MP4, MOV or M4V up to 100 MB.")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0)
    with os.fdopen(os.open(file, flags), "rb") as stream:
        info = os.fstat(stream.fileno())
        if not os.path.samestat(before, info) or info.st_nlink != 1:
            raise ValueError("The file changed. Select it again.")
        head = stream.read(16)
        valid = head.startswith(b"\xff\xd8\xff") if image else len(head) >= 12 and head[4:8] == b"ftyp"
        if not valid or not os.path.samestat(info, file.lstat()):
            raise ValueError("The file changed or is not a supported JPEG or video.")
        return [info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns]


def _current(data: TaskSet, expected: Todo) -> Todo:
    current = data.require(expected.id, expected.project)
    if current.to_dict() != expected.to_dict():
        raise ValueError("This task changed. Reload it before editing or opening media.")
    return current


def attach(store: Storage, expected: Todo, value: str, *, remote: bool = False) -> None:
    reserved = None
    try:
        with store.transaction():
            data = TaskSet(store)
            task = _current(data, expected)
            data.editing(task)
            if remote:
                entry = link(value)
                if entry is None:
                    raise ValueError("Use a public HTTPS link without sign-in details.")
                if entry in items(task):
                    raise ValueError("This link is already in the description.")
                body = task.description or ""
                task.description = body + ("\n" if body else "") + value
                if entry not in items(task):
                    raise ValueError("Keep up to 12 links within 65,536 characters. Remove trailing punctuation.")
                style = task.custom_fields.get(writing.BODY)
                if isinstance(style, dict) and writing.valid_runs(body, style):
                    style["for"] = writing.signature(task.description)
                task.custom_fields["zenUseDescription"] = True
            else:
                names = task.custom_fields.get(KEY, [])
                if not isinstance(names, list) or len(names) != sum(row.local for row in items(task)):
                    raise ValueError("Repair the task’s attachment list on the original device first.")
                if len(names) >= LIMIT:
                    raise ValueError("Keep up to eight attachments per task.")
                file = Path(value).expanduser().absolute()
                record = {"task": task.id, "file": str(file), "identity": _identity(file)}
                suffix = file.suffix.lower().replace(".jpeg", ".jpg")
                name = str(uuid4()).upper() + suffix
                private = _path(store, name)
                with private.open("xb"):
                    pass
                reserved = private
                write_text_atomic(private, json.dumps(record, ensure_ascii=False))
                task.custom_fields[KEY] = [*names, name]
            data.save()
    except BaseException:
        if reserved is not None:
            reserved.unlink(missing_ok=True)
        raise


def detach(store: Storage, expected: Todo, entry: Media) -> None:
    with store.transaction():
        data = TaskSet(store)
        task = _current(data, expected)
        if not entry.local or entry not in items(task):
            raise ValueError("Use Edit to remove a link from the description.")
        data.editing(task)
        task.custom_fields[KEY].remove(entry.target)
        if not task.custom_fields[KEY]:
            del task.custom_fields[KEY]
        data.save()
    # Only remove a private reference created for this task. Never delete
    # the original file, including when an incoming UUID belongs elsewhere.
    try:
        ref = _path(store, entry.target)
        if ref.exists():
            record = json.loads(read_regular(ref, 16384)[0])
            if isinstance(record, dict) and record.get("task") == expected.id:
                ref.unlink()
    except (OSError, ValueError, RecursionError):
        raise ValueError("Detached. The private file reference could not be cleared. Check the CLI profile.") from None


def open_item(store: Storage, expected: Todo, entry: Media) -> None:
    """Call only after displaying the selected item and confirming the action."""
    with store.transaction():
        if entry not in items(_current(TaskSet(store), expected)):
            raise ValueError("This item is no longer attached.")
        if entry.local:
            try:
                record = json.loads(read_regular(_path(store, entry.target), 16384)[0])
                if not isinstance(record, dict) or record.get("task") != expected.id:
                    raise ValueError
                file = Path(record["file"])
                if record.get("identity") != _identity(file):
                    raise ValueError
            except (KeyError, ValueError, OSError, TypeError, RecursionError):
                raise ValueError("File unavailable on this device or changed. Reattach the original here.") from None
            if sys.platform != "darwin":
                raise ValueError("Local playback needs Quick Look on a Mac.")
            command = ["/usr/bin/qlmanage", "-p", str(file)]
        else:
            if sys.platform != "darwin":
                raise ValueError("Open this HTTPS link in your browser.")
            command = ["/usr/bin/open", entry.target]
    process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                               start_new_session=True)
    threading.Thread(target=process.wait, daemon=True).start()
