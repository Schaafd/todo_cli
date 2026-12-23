"""Storage layer for Todo CLI using markdown files with YAML frontmatter."""

import json
import os
import re
import tempfile
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional, Tuple

from .config import ConfigModel
from .core.errors import StorageError, ValidationError
from .domain import Priority, Project, Todo, TodoStatus
from .utils.datetime import ensure_aware, max_utc, min_utc, now_utc
from .validation import validate_project_name, validate_removal, validate_todo_id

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
        extra = {
            k: v
            for k, v in todo.to_dict().items()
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


def write_text_atomic(path: Path, content: str) -> None:
    """Store UTF-8 without platform newline conversion, including iCalendar CRLF."""
    write_bytes_atomic(path, content.encode("utf-8"))


def write_bytes_atomic(path: Path, content: bytes) -> None:
    """Write via a same-directory temp file and atomic replace."""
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

        tmp_path.replace(path)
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
        self._originals: dict[Path, Optional[str]] | None = None
        self._ensure_directories()

    @contextmanager
    def transaction(self):
        """Serialize local read/modify/write cycles. Roll back prior replacements on failure."""
        from filelock import FileLock, Timeout

        if self._originals is not None:
            yield self
            return
        lock = FileLock(str(Path(self.config.data_dir) / ".write.lock"), timeout=10)
        try:
            lock.acquire()
        except (Timeout, OSError) as exc:
            raise StorageError(
                "Cannot acquire the task write lock.", suggestion="Check permissions or retry shortly."
            ) from exc
        self._originals = {}
        try:
            yield self
        except BaseException:
            for path, original in reversed(self._originals.items()):
                if original is None:
                    path.unlink(missing_ok=True)
                else:
                    self._write_text_atomic(path, original)
            raise
        finally:
            self._originals = None
            lock.release()

    def _ensure_directories(self):
        """Ensure necessary directories exist."""
        Path(self.config.data_dir).mkdir(parents=True, exist_ok=True)
        Path(self.config.data_dir, "projects").mkdir(parents=True, exist_ok=True)
        Path(self.config.backup_dir).mkdir(parents=True, exist_ok=True)

    _write_text_atomic = staticmethod(write_text_atomic)

    def load_project(self, project_name: str) -> Tuple[Project, List[Todo]]:
        """Load a project and its todos from markdown file."""
        project_name = validate_project_name(project_name)
        project_path = self.config.get_project_path(project_name)

        if not project_path.exists():
            # Create default project
            project = Project(name=project_name)
            return project, []

        try:
            with open(project_path, "r", encoding="utf-8") as f:
                content = f.read()
                stamp = datetime.fromtimestamp(os.fstat(f.fileno()).st_mtime, tz=timezone.utc)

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

            remember = self._originals is not None and project_path not in self._originals
            if remember:
                original = project_path.read_text(encoding="utf-8") if project_path.exists() else None
            self._write_text_atomic(project_path, content)
            if remember and self._originals is not None:
                self._originals[project_path] = original

            return True

        except Exception as e:
            if isinstance(e, StorageError):
                raise
            raise StorageError(
                f"Could not save project '{project.name}': {e}",
                suggestion="Check file permissions and available disk space.",
            ) from e

    def list_projects(self) -> List[str]:
        """List all available projects."""
        projects_dir = Path(self.config.data_dir) / "projects"
        if not projects_dir.exists():
            return []

        project_files = projects_dir.glob("*.md")
        return sorted(f.stem for f in project_files if f.is_file())

    def delete_project(self, project_name: str) -> bool:
        """Delete a project file."""
        project_name = validate_project_name(project_name)
        project_path = self.config.get_project_path(project_name)

        try:
            if project_path.exists():
                if not self.backup_project(project_name):
                    raise StorageError(f"Could not back up project '{project_name}' before removal.")
                if self._originals is not None and project_path not in self._originals:
                    self._originals[project_path] = project_path.read_text(encoding="utf-8")
                project_path.unlink()
                return True
            return False
        except Exception as e:
            raise StorageError(
                f"Could not delete project '{project_name}': {e}",
                suggestion="Check file permissions and try again.",
            ) from e

    def backup_project(self, project_name: str, backup_path: Optional[Path] = None) -> bool:
        """Create a backup of a project file."""
        project_name = validate_project_name(project_name)
        project_path = self.config.get_project_path(project_name)

        if not project_path.exists():
            return False

        if backup_path is None:
            timestamp = now_utc().strftime("%Y-%m-%d_%H-%M-%S-%f")
            backup_dir = self.config.get_backup_path(timestamp)
            backup_dir.mkdir(parents=True, exist_ok=True)
            backup_path = backup_dir / f"{project_name}.md"

        try:
            import shutil

            backup_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(project_path, backup_path)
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
