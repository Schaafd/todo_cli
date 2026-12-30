"""Storage layer for Todo CLI using markdown files with YAML frontmatter."""

import errno
import json
import os
import re
import tempfile
from threading import local
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional, Tuple

from . import access
from .config import ConfigModel
from .core.errors import StorageError, ValidationError
from .domain import Priority, Project, Todo, TodoStatus
from .safe_files import PROJECT_BYTES, project_files, read_regular, require_directory, require_regular
from .utils.datetime import ensure_aware, max_utc, min_utc, now_utc
from .validation import validate_display, validate_project_name, validate_removal, validate_todo_id

# ID comment handling utilities
ID_COMMENT_RE = re.compile(r"<!--\s*id\s*:\s*(\d+)\s*-->")
TASK_LINE_RE = re.compile(r"^- \[( |/|[xX]|-|!)\]\s+")


def extract_last_id_and_strip(text: str) -> Tuple[Optional[int], str]:
    """Extract the last ID comment and strip all ID comments from text.

    Args:
        text: Text that may contain ID comments

    Returns:
        Tuple of (last_id, cleaned_text) where:
        - last_id is the numeric value of the last ID comment, or None if no IDs
        - cleaned_text is the text with all ID comments removed and whitespace normalized
    """
    ids = ID_COMMENT_RE.findall(text)
    cleaned = ID_COMMENT_RE.sub("", text)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return (int(ids[-1]) if ids else None, cleaned)


# Metadata follows the ID boundary. A literal title can therefore contain tokens
# such as "@work" or "[PINNED]" without changing on the next edit.
_CHECKBOX = {
    TodoStatus.PENDING: "- [ ]",
    TodoStatus.IN_PROGRESS: "- [/]",
    TodoStatus.COMPLETED: "- [x]",
    TodoStatus.CANCELLED: "- [-]",
    TodoStatus.BLOCKED: "- [!]",
}
_STATUS = {box: status for status, box in _CHECKBOX.items()}
_LEGACY_CONTEXTS = {"home", "work", "phone", "office", "computer", "errands", "online"}
_TOKEN = re.compile(
    r"(?<!\S)(?:[@+&*][\w.-]+|ctx:[\w.-]+|[%][\w:-]+|[!^]\d{4}-\d\d-\d\d"
    r"|~(?:low|medium|high|critical)|\[PINNED\]|\(waiting: [^)]+\)|\(parent: \d+\))(?=\s|$)"
)
_EXTRA = "<!-- todo:"
_INLINE_FIELDS = {"id", "text", "project", "status", "completed", "priority", "pinned", "parent_id", "children"}


class TodoMarkdownFormat:
    """Editable checkbox, literal title, stable ID, inline fields and compact extension data."""

    @staticmethod
    def to_markdown(todo: Todo) -> str:
        title = todo.text.replace("&", "&amp;").replace("<!--", "&lt;!--")
        if "\n" in title or "\r" in title:
            raise ValueError("Task titles must fit on a single line.")
        parts = [_CHECKBOX[todo.status], title, f"<!-- id:{todo.id} -->"]
        fields = todo.to_dict()
        validate_display(fields)
        extra = {
            k: v
            for k, v in fields.items()
            if k not in _INLINE_FIELDS and (v or (k == "time_estimate" and v is not None))
        }
        if todo.energy_level == "medium":
            extra.pop("energy_level", None)
        if todo.completed:
            extra.pop("progress", None)
        for key, marker in (("tags", "@"), ("context", "ctx:"), ("assignees", "+"), ("stakeholders", "&")):
            values = getattr(todo, key)
            if all(_TOKEN.fullmatch(marker + value) for value in values):
                parts.extend(marker + value for value in values)
                extra.pop(key, None)
        for key, marker in (("due_date", "!"), ("start_date", "^")):
            value = getattr(todo, key)
            if value:
                parts.append(marker + value.date().isoformat())
        for key, marker in (("effort", "*"), ("recurrence", "%")):
            token = marker + (getattr(todo, key) or "")
            if _TOKEN.fullmatch(token):
                parts.append(token)
                extra.pop(key, None)
        if todo.priority != Priority.MEDIUM:
            parts.append("~" + todo.priority.value)
        if todo.pinned:
            parts.append("[PINNED]")
        if todo.parent_id is not None:
            parts.append(f"(parent: {todo.parent_id})")
        payload = json.dumps(extra, ensure_ascii=False, separators=(",", ":"))
        parts.append(_EXTRA + payload.replace("<", r"\u003c").replace(">", r"\u003e") + " -->")
        return " ".join(parts)

    @staticmethod
    def from_markdown(
        line: str, project: str = "inbox", line_id: Optional[int] = None, fallback_time: str | None = None
    ) -> Optional[Todo]:
        if not TASK_LINE_RE.match(line):
            return None
        status = _STATUS[line[:5].lower()]
        body = line[5:].strip()
        body, marker, payload = body.partition(_EXTRA)
        todo_id: int | None
        if marker:
            if not payload.endswith("-->"):
                raise ValueError("Incomplete task metadata")
            data = json.loads(payload[:-3])
            ids = list(ID_COMMENT_RE.finditer(body))
            if not ids:
                raise ValueError("Missing task ID")
            boundary = ids[-1]
            todo_id = int(boundary[1])
            text = (
                ID_COMMENT_RE.sub("", body[: boundary.start()]).strip().replace("&lt;!--", "<!--").replace("&amp;", "&")
            )
            tokens = body[boundary.end() :]
        else:
            data = {}
            todo_id, tokens = extract_last_id_and_strip(body)
            text = ""
        data.update(
            id=todo_id or line_id or 1, project=project, status=status.value, completed=status == TodoStatus.COMPLETED
        )
        # A legacy row has no timestamp. Repeated reads must identify the same
        # task, especially when comparing state for a sync or undo.
        if fallback_time:
            data.setdefault("created", fallback_time)
            data.setdefault("modified", fallback_time)
            if status == TodoStatus.COMPLETED:
                data.setdefault("completed_date", fallback_time)
        dates = {"!": "due_date", "^": "start_date"}
        original_dates = {key: data.pop(key, None) for key in dates.values()}

        def extract(match: re.Match) -> str:
            token = match[0]
            prefix, value = token[0], token[1:]
            if prefix in dates:
                key = dates[prefix]
                original = original_dates[key]
                try:
                    day = datetime.fromisoformat(value).replace(tzinfo=timezone.utc)
                except ValueError:
                    return token
                data[key] = original if original and original[:10] == value else day.isoformat()
            elif prefix in "@+&":
                key = {"@": "tags", "+": "assignees", "&": "stakeholders"}[prefix]
                if not marker and prefix == "@" and value in _LEGACY_CONTEXTS:
                    key = "context"
                data.setdefault(key, []).append(value)
            elif token.startswith("ctx:"):
                data.setdefault("context", []).append(token[4:])
            elif token.startswith("(parent:"):
                data["parent_id"] = int(token[9:-1])
            elif token.startswith("(waiting:"):
                data["waiting_for"] = [part.strip() for part in token[10:-1].split(",")]
            elif token == "[PINNED]":
                data["pinned"] = True
            else:
                data[{"~": "priority", "*": "effort", "%": "recurrence"}[prefix]] = value
            return ""

        remainder = " ".join(_TOKEN.sub(extract, tokens).split())
        data["text"] = " ".join(filter(None, (text, remainder)))
        validate_display(data)
        return Todo.from_dict(data)

    @staticmethod
    def read_detail(todo: Todo, line: str) -> None:
        """Recover indented details written by earlier releases."""
        label, _, value = line.partition(": ")
        if label == "URL":
            todo.url = value
        elif label == "Note":
            todo.notes.append(value)
        elif label == "Files":
            todo.files = value.split(", ")
        elif label == "Progress" and value.rstrip("%").isdigit():
            todo.progress = int(value.rstrip("%")) / 100
        elif label in {"Estimate", "Time spent"} and value.rstrip("m").isdigit():
            setattr(todo, "time_estimate" if label == "Estimate" else "time_spent", int(value.rstrip("m")))
        else:
            todo.description = "\n".join(filter(None, (todo.description, line)))


class ProjectMarkdownFormat:
    """Handles conversion between Project objects and markdown files."""

    @staticmethod
    def to_markdown(project: Project, todos: List[Todo]) -> str:
        """Convert project and todos to markdown file with YAML frontmatter."""
        # Create frontmatter
        frontmatter_data = project.to_dict()
        validate_display(frontmatter_data)
        notes = frontmatter_data.pop("markdown_notes", "")

        # Create markdown content
        content_lines = []

        # Project title and description
        content_lines.append(f"# {project.display_name or project.name}")
        content_lines.append("")

        if project.description:
            content_lines.append(project.description)
            content_lines.append("")

        if notes:
            content_lines.extend([notes, ""])

        # Group todos by status and priority
        pinned_todos = [t for t in todos if t.pinned and not t.completed]
        active_todos = [t for t in todos if not t.completed and not t.pinned]
        completed_todos = [t for t in todos if t.completed]

        if pinned_todos:
            content_lines.append("## Pinned Tasks")
            content_lines.append("")
            for todo in pinned_todos:
                content_lines.append(TodoMarkdownFormat.to_markdown(todo))
            content_lines.append("")

        if active_todos:
            content_lines.append("## Active Tasks")
            content_lines.append("")
            # Sort by priority then due date
            priority_order = {
                Priority.CRITICAL: 0,
                Priority.HIGH: 1,
                Priority.MEDIUM: 2,
                Priority.LOW: 3,
            }
            # Normalize datetimes to avoid naive vs aware comparison errors
            active_todos.sort(
                key=lambda t: (
                    priority_order.get(t.priority, 2),
                    ensure_aware(t.due_date) if getattr(t, "due_date", None) else max_utc(),
                )
            )

            for todo in active_todos:
                content_lines.append(TodoMarkdownFormat.to_markdown(todo))
            content_lines.append("")

        if completed_todos:
            content_lines.append("## Completed Tasks")
            content_lines.append("")
            for todo in sorted(
                completed_todos,
                key=lambda t: ensure_aware(t.completed_date) or min_utc(),
                reverse=True,
            ):
                content_lines.append(TodoMarkdownFormat.to_markdown(todo))

        # Combine frontmatter and content
        content = "\n".join(content_lines)

        # Create frontmatter post
        import frontmatter

        post = frontmatter.Post(content, **frontmatter_data)

        return frontmatter.dumps(post)

    @staticmethod
    def from_markdown(
        content: str, filename_project: str | None = None, file_stamp: datetime | None = None
    ) -> Tuple[Project, List[Todo]]:
        """Parse managed checkboxes, keeping prose and code distinct from tasks."""
        import frontmatter

        post = frontmatter.loads(content)
        project_data = dict(post.metadata)
        validate_display(project_data)
        validate_display(post.content)
        if (
            not project_data.get("name")
            and filename_project
            and any(TASK_LINE_RE.match(line) for line in post.content.splitlines())
        ):
            project_data.setdefault("name", filename_project)
        if file_stamp:
            project_data.setdefault("created", file_stamp)
            project_data.setdefault("modified", file_stamp)
        project = Project.from_dict(project_data)
        fallback_time = (file_stamp or project.modified).isoformat()
        body = post.content
        title = f"# {project.display_name or project.name}"
        if body == title or body.startswith(title + "\n"):
            body = body[len(title) :].lstrip("\n")
        description = project.description or ""
        if description and (body == description or body.startswith(description + "\n")):
            body = body[len(description) :].lstrip("\n")

        todos = []
        notes = []
        fence = None
        last_task = None
        headings = {"## Pinned Tasks", "## Active Tasks", "## Completed Tasks"}
        todo_id_counter = max((int(m[1]) for m in ID_COMMENT_RE.finditer(body)), default=0) + 1
        for line in body.split("\n"):
            stripped = line.lstrip()
            if fence or stripped.startswith(("```", "~~~")):
                notes.append(line)
                if fence is None:
                    fence = stripped[:3]
                elif stripped.startswith(fence) and not stripped.strip(fence[0]).strip():
                    fence = None
                last_task = None
                continue
            if line.startswith("  - ") and last_task is not None:
                TodoMarkdownFormat.read_detail(last_task, line[4:])
                continue
            last_task = TodoMarkdownFormat.from_markdown(line, project.name, todo_id_counter, fallback_time)
            if last_task is not None:
                todos.append(last_task)
                if last_task.id == todo_id_counter:
                    todo_id_counter += 1
            elif line not in headings:
                notes.append(line)
        if fence:
            raise ValueError("Close the Markdown code fence before editing this project.")
        project.markdown_notes = "\n".join(notes).strip("\n") or project.markdown_notes

        todos_by_id = {todo.id: todo for todo in todos}
        # The Markdown groups change as tasks are completed, moved or undone.
        # Derive children in stable ID order, matching Task Zen's Book.children.
        for todo in sorted((row for row in todos if row.parent_id is not None), key=lambda row: row.id):
            if todo.parent_id is not None and todo.parent_id in todos_by_id:
                parent = todos_by_id[todo.parent_id]
                if todo.id not in parent.children:
                    parent.children.append(todo.id)

        return project, todos


def write_text_atomic(path: Path, content: str, *, replace: bool = True) -> None:
    """Store UTF-8 without platform newline conversion, including iCalendar CRLF."""
    write_bytes_atomic(path, content.encode("utf-8"), replace=replace)


def _publish_new(tmp: Path, path: Path) -> None:
    """Publish a complete report or backup without replacing a concurrent writer."""
    if os.name == "nt":
        tmp.rename(path)  # Windows rename refuses an existing destination.
        return
    try:
        os.link(tmp, path)
    except OSError as error:
        if error.errno not in {errno.EPERM, errno.ENOSYS, errno.ENOTSUP, errno.EOPNOTSUPP}:
            raise
        # Some removable volumes cannot link files. Reserve the name with
        # exclusive creation before moving the finished file into place.
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            reservation = os.fstat(fd)
            current = path.lstat()
            if not os.path.samestat(reservation, current) or current.st_size or current.st_nlink != 1:
                raise FileExistsError(f"The destination changed. Choose another name for {path.name}.")
            try:
                tmp.replace(path)
            except OSError:
                current = path.lstat()
                if not current.st_size and os.path.samestat(reservation, current):
                    path.unlink()
                raise
        finally:
            os.close(fd)
    else:
        tmp.unlink()


def write_bytes_atomic(path: Path, content: bytes, *, replace: bool = True) -> None:
    """Stage beside the destination. Only overwrite when explicitly allowed."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = None

    try:
        with tempfile.NamedTemporaryFile(
            "wb",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as tmp_file:
            tmp_path = Path(tmp_file.name)
            tmp_file.write(content)
            tmp_file.flush()
            os.fsync(tmp_file.fileno())

        if replace:
            tmp_path.replace(path)
        else:
            _publish_new(tmp_path, path)
    except Exception:
        if tmp_path is not None:
            try:
                tmp_path.unlink(missing_ok=True)
            except OSError:
                pass
        raise


class Storage:
    """File-based storage for Todo CLI using markdown files."""

    def __init__(self, config: ConfigModel):
        self.config = config
        # One server instance can be used by independent request threads.
        self._transaction = local()
        self._folders: tuple[tuple[int, int], ...] | None = None
        self._ensure_directories()
        self._folders = self._check_paths()
        self._backup_info = self.config.get_backup_path().lstat()

    @contextmanager
    def transaction(self):
        """Serialize edits and roll back only files we still own."""
        from filelock import FileLock, Timeout

        if getattr(self._transaction, "originals", None) is not None:
            yield self
            return
        access.check_workspace_path(Path(self.config.data_dir))
        self._check_paths()
        lock = FileLock(str(Path(self.config.data_dir) / ".write.lock"), timeout=10)
        try:
            lock.acquire()
        except (Timeout, OSError) as exc:
            raise StorageError(
                "Cannot acquire the task write lock.", suggestion="Check permissions or retry shortly."
            ) from exc
        state = self._transaction
        state.originals = {}
        state.expected = {}
        try:
            self._check_paths()
            yield self
            self._check_paths()
        except BaseException as error:
            for path, original in reversed(state.originals.items()):
                try:
                    # Another device may have replaced one project since our write.
                    if self._snapshot(path) != state.expected[path]:
                        error.add_note(f"Kept a concurrent edit in {path.name}. Check this project before retrying.")
                        continue
                    if original is None:
                        path.unlink(missing_ok=True)
                    else:
                        write_bytes_atomic(path, original)
                except Exception as failure:
                    error.add_note(f"Could not restore {path.name}: {failure}")
            raise
        finally:
            state.originals = None
            state.expected = None
            lock.release()

    def _check_paths(self) -> tuple[tuple[int, int], ...]:
        root = Path(self.config.data_dir)
        try:
            # A transaction's rollback must never touch an identically named
            # copy in a folder that replaced the one we opened.
            folders = tuple(
                (info.st_dev, info.st_ino)
                for directory in (root, root / "projects")
                if (info := require_directory(directory)) is not None
            )
            if self._folders is not None and folders != self._folders:
                raise StorageError("The workspace folder changed. Reopen it before editing.")
            require_directory(Path(self.config.backup_dir))
            require_regular(root / ".write.lock", missing=True)
            return folders
        except (OSError, ValueError) as error:
            raise StorageError(f"Unsafe workspace path. {error}") from error

    def _ensure_directories(self):
        self._check_paths()
        for folder in (Path(self.config.data_dir), Path(self.config.data_dir, "projects"), Path(self.config.backup_dir)):
            folder.mkdir(mode=0o700, parents=True, exist_ok=True)

    def _snapshot(self, path: Path) -> bytes | None:
        self._check_paths()
        if any((path.parent / (prefix + path.name + ".icloud")).exists() for prefix in (".", "")):
            raise StorageError("Download this project in Files or Finder before editing it.")
        try:
            if require_regular(path, missing=True) is None:
                return None
            data, _ = read_regular(path, PROJECT_BYTES)
            if not data.strip():
                raise ValueError("The project is empty. Check that it finished downloading.")
            return data
        except (OSError, ValueError) as error:
            raise StorageError(f"Could not load project '{path.stem}': {error}") from error

    def _check_current(self, path: Path) -> bytes | None:
        original = self._snapshot(path)
        expected = getattr(self._transaction, "expected", None)
        if expected is not None and path in expected and expected[path] != original:
            raise StorageError(f"{path.name} changed during this edit. Reload and try again.")
        return original

    def _remember(self, path: Path, before: bytes | None, after: bytes | None) -> None:
        if getattr(self._transaction, "originals", None) is not None:
            self._transaction.originals.setdefault(path, before)
            self._transaction.expected[path] = after

    _write_text_atomic = staticmethod(write_text_atomic)

    def load_project(self, project_name: str) -> Tuple[Project, List[Todo]]:
        """Load a project and its todos from markdown file."""
        project_name = validate_project_name(project_name)
        project_path = self.config.get_project_path(project_name)

        data = self._check_current(project_path)
        if getattr(self._transaction, "expected", None) is not None:
            self._transaction.expected[project_path] = data
        if data is None:
            return Project(name=project_name), []

        try:
            content = data.decode("utf-8")
            stamp = datetime.fromtimestamp(project_path.lstat().st_mtime, tz=timezone.utc)
            project, todos = ProjectMarkdownFormat.from_markdown(content, project_name, stamp)
            if project.name != project_name:
                raise ValueError(f"File declares a different project ({project.name!r})")
            return project, todos

        except Exception as e:
            raise StorageError(
                f"Could not load project '{project_name}': {e}",
                suggestion="Check the project markdown file or restore from backup.",
            ) from e

    def save_project(self, project: Project, todos: List[Todo]) -> bool:
        """Save a project and its todos to markdown file."""
        project.name = validate_project_name(project.name)
        project_path = self.config.get_project_path(project.name)

        # Safety check: detect duplicate IDs before saving
        ids = [t.id for t in todos]
        if len(ids) != len(set(ids)):
            raise ValueError(f"Duplicate todo IDs detected in project '{project.name}': {ids}")

        try:
            # Update project stats
            try:
                project.update_stats(todos)
            except Exception as stats_error:
                raise StorageError(
                    f"Could not update stats for project '{project.name}': {stats_error}"
                ) from stats_error

            # Generate markdown content
            content = ProjectMarkdownFormat.to_markdown(project, todos)

            encoded = content.encode("utf-8")
            if len(encoded) > PROJECT_BYTES:
                raise StorageError("This project exceeds 16 MB. Split it into smaller projects.")
            original = self._check_current(project_path)
            access.check_workspace_path(project_path)
            self._write_text_atomic(project_path, content)
            self._remember(project_path, original, encoded)
            return True

        except Exception as e:
            if isinstance(e, (StorageError, ValidationError)):
                raise
            raise StorageError(
                f"Could not save project '{project.name}': {e}",
                suggestion="Check file permissions and available disk space.",
            ) from e

    def list_projects(self) -> List[str]:
        """List all available projects."""
        projects_dir = Path(self.config.data_dir) / "projects"
        self._check_paths()
        try:
            files = project_files(projects_dir)
        except (OSError, ValueError) as error:
            raise StorageError(f"Cannot list projects. {error}") from error
        return [path.stem for path in files]

    def delete_project(self, project_name: str) -> bool:
        """Delete a project file."""
        project_name = validate_project_name(project_name)
        project_path = self.config.get_project_path(project_name)

        try:
            access.check_workspace_path(project_path)
            original = self._check_current(project_path)
            if original is None:
                return False
            if not self.backup_project(project_name):
                raise StorageError(f"Could not back up project '{project_name}' before removal.")
            if self._snapshot(project_path) != original:
                raise StorageError("The project changed while backing it up. Refresh and try again.")
            project_path.unlink()
            self._remember(project_path, original, None)
            return True
        except Exception as e:
            raise StorageError(
                f"Could not delete project '{project_name}': {e}",
                suggestion="Check file permissions and try again.",
            ) from e

    def backup_directory(self) -> Path:
        """Keep backups in the folder opened for this profile, even across a long export."""
        folder = self.config.get_backup_path()
        try:
            info = require_directory(folder)
        except (OSError, ValueError) as error:
            raise StorageError("Cannot safely access the backup folder.") from error
        if info is None or not os.path.samestat(info, self._backup_info):
            raise StorageError("The backup folder changed. Reopen this workspace and try again.")
        return folder

    def backup_project(self, project_name: str, backup_path: Optional[Path] = None) -> bool:
        """Create a backup of a project file."""
        project_name = validate_project_name(project_name)
        project_path = self.config.get_project_path(project_name)

        data = self._check_current(project_path)
        if data is None:
            return False
        try:
            automatic = backup_path is None
            if backup_path is None:
                timestamp = now_utc().strftime("%Y-%m-%d_%H-%M-%S-%f")
                backup_path = self.backup_directory() / timestamp / f"{project_name}.md"
            require_directory(backup_path.parent)
            require_regular(backup_path, missing=True)
            if backup_path.resolve() == project_path.resolve():
                raise ValueError("Choose a different destination for the backup.")
            backup_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            if automatic:
                self.backup_directory()
            write_bytes_atomic(backup_path, data, replace=not automatic)
            if automatic:
                # A successful copy can authorize deletion of its source.
                self.backup_directory()
            return True
        except Exception as e:
            raise StorageError(
                f"Could not back up project '{project_name}': {e}",
                suggestion="Check backup directory permissions.",
            ) from e

    def get_next_todo_id(self, project_name: Optional[str] = None) -> int:
        """Get the next available todo ID globally across all projects.

        Args:
            project_name: Optional project name (kept for backward compatibility)

        Returns:
            Next unique ID across all projects
        """
        return max((t.id for t in self.get_all_todos()), default=0) + 1

    def get_all_projects(self) -> List[str]:
        """Get all project names (alias for list_projects)."""
        return self.list_projects()

    def get_all_todos(self) -> List[Todo]:
        """Get all todos from all projects.

        Returns:
            List of all todos across all projects
        """
        all_todos = []
        projects = self.list_projects()

        # Include default project if no projects exist
        if not projects:
            projects = [self.config.default_project]

        for project_name in projects:
            _, todos = self.load_project(project_name)
            if todos:
                all_todos.extend(todos)

        return all_todos

    def get_todo(self, todo_id: int, project: Optional[str] = None) -> Optional[Todo]:
        """Get a specific todo by ID.

        Args:
            todo_id: ID of the todo to find
            project: Optional project name to search in (searches all if None)

        Returns:
            Todo object if found, None otherwise
        """
        todo_id = validate_todo_id(todo_id)
        project = validate_project_name(project)

        found = self.find_task(todo_id, project)
        return found[2] if found else None

    def find_task(self, todo_id: int, project: Optional[str] = None):
        """Resolve a legacy ID only if the supplied scope identifies exactly one row."""
        found = None
        for name in [project] if project else self.list_projects():
            obj, todos = self.load_project(name)
            for todo in todos:
                if todo.id != todo_id:
                    continue
                if found:
                    raise StorageError(
                        f"Task {todo_id} occurs in multiple projects or rows.",
                        suggestion="Specify a project or repair duplicate IDs before continuing.",
                    )
                found = obj, todos, todo
        return found

    def add_todo(self, todo: Todo) -> int:
        """Add a new todo to storage.

        Args:
            todo: Todo object to add

        Returns:
            ID of the added todo
        """
        project_name = validate_project_name(todo.project or self.config.default_project)
        todo.project = project_name
        with self.transaction():
            project, todos = self.load_project(project_name)
            ids = {t.id for t in todos}
            for name in self.list_projects():
                if name != project_name:
                    ids.update(t.id for t in self.load_project(name)[1])
            if todo.id <= 0 or todo.id in ids:
                todo.id = max(ids, default=0) + 1
            todos.append(todo)
            self.save_project(project, todos)
            return todo.id

    def update_todo(self, todo: Todo) -> bool:
        """Update an existing todo in storage.

        Args:
            todo: Todo object with updated data

        Returns:
            True if updated successfully, False otherwise
        """
        todo.id = validate_todo_id(todo.id)
        project_name = validate_project_name(todo.project or self.config.default_project)
        todo.project = project_name
        with self.transaction():
            found = self.find_task(todo.id)
            if not found:
                return False
            project, todos, existing = found
            if todo.completed and not existing.completed and todo.recurrence:
                from .application.repetition import save_changes
                from .services.operation_history import OperationRecord

                affected = {project.name: (project, todos)}
                if project.name == project_name:
                    todos[todos.index(existing)] = todo
                else:
                    target, destination = self.load_project(project_name)
                    affected[project_name] = (target, [*destination, todo])
                    todos.remove(existing)
                save_changes(self, affected, [OperationRecord.create(
                    "edit", todo_id=todo.id, before=existing, after=todo
                )])
                return True
            if project.name == project_name:
                todos[todos.index(existing)] = todo
            else:
                target, destination = self.load_project(project_name)
                self.save_project(target, [*destination, todo])
                todos.remove(existing)
            return self.save_project(project, todos)

    def delete_todo(self, todo_id: int, project: Optional[str] = None) -> bool:
        """Delete a todo from storage.

        Args:
            todo_id: ID of the todo to delete
            project: Optional project name to search in (searches all if None)

        Returns:
            True if deleted successfully, False otherwise
        """
        todo_id = validate_todo_id(todo_id)
        project = validate_project_name(project)

        with self.transaction():
            found = self.find_task(todo_id, project)
            if not found:
                return False
            project_obj, todos, todo = found
            validate_removal(todo)
            if todo.children:
                raise ValidationError("Remove subtasks before deleting a parent.")
            todos.remove(todo)
            return self.save_project(project_obj, todos)


# Global storage instance
_storage_instance: Optional[Storage] = None


def get_storage() -> Storage:
    """Get the global storage instance.

    Returns:
        Storage instance initialized with current config
    """
    global _storage_instance

    from .config import get_config

    config = get_config()
    if _storage_instance is None or _storage_instance.config is not config:
        _storage_instance = Storage(config)

    return _storage_instance


def reset_storage() -> None:
    """Reset the global storage instance (useful for testing)."""
    global _storage_instance
    _storage_instance = None
