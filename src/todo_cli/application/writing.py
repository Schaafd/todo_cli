"""The same six inline styles, text fingerprints and UTF-16 offsets as Apple."""
import base64
import hashlib
from typing import Any

from rich.text import Text

from ..core.errors import ValidationError

STYLES = {
    "bold": (1, "bold"), "italic": (2, "italic"), "underline": (4, "underline"), "strike": (8, "strike"),
    "highlight": (16, "#101820 on #ffda85"), "code": (32, "#a1e6de on #173334"),
}
TITLE = "zenTitleStyle"
BODY = "zenBodyStyle"


def signature(text: str) -> str:
    return base64.b64encode(hashlib.sha256(text.encode("utf-8")).digest()).decode("ascii")


def _offsets(text: str) -> dict[int, int]:
    offset = 0
    result = {0: 0}
    for index, char in enumerate(text, 1):
        offset += 2 if ord(char) > 65535 else 1
        result[offset] = index
    return result


def valid_runs(text: str, metadata: Any) -> list[tuple[int, int, int]]:
    if (not isinstance(metadata, dict) or set(metadata) != {"for", "runs"} or metadata["for"] != signature(text)
            or not isinstance(metadata["runs"], list) or not 1 <= len(metadata["runs"]) <= 512):
        return []
    boundaries = _offsets(text)
    previous = 0
    out = []
    for span in metadata["runs"]:
        if not isinstance(span, list) or len(span) != 3 or not all(type(n) is int for n in span):
            return []
        start, length, flags = span
        end = start + length
        if (start < previous or length < 1 or not 1 <= flags <= 63
                or start not in boundaries or end not in boundaries):
            return []
        out.append((boundaries[start], boundaries[end], flags))
        previous = end
    return out


def formatted(text: str, metadata: Any) -> Text:
    result = Text(text)
    for first, last, flags in valid_runs(text, metadata):
        for bit, style in STYLES.values():
            if flags & bit:
                result.stylize(style, first, last)
    return result


def applying(text: str, metadata: Any, style: str, start: int = 0, end: int | None = None) -> dict[str, Any] | None:
    """Toggle an existing selection. Offsets from the terminal are character indexes."""
    end = len(text) if end is None else end
    if style not in {*STYLES, "clear"} or not 0 <= start < end <= len(text) or len(text) > 65_536:
        raise ValidationError("Select a nonempty passage and a supported style.")
    masks = [0] * len(text)
    for first, last, flags in valid_runs(text, metadata):
        masks[first:last] = [flags] * (last - first)
    bit = STYLES.get(style, (0, ""))[0]
    remove = all(n & bit for n in masks[start:end])
    for pos in range(start, end):
        masks[pos] = (masks[pos] & ~bit if remove else masks[pos] | bit) if bit else 0
    offsets = list(_offsets(text))
    result = []
    i = 0
    while i < len(masks):
        j = i + 1
        while j < len(masks) and masks[j] == masks[i]:
            j += 1
        if masks[i]:
            result.append([offsets[i], offsets[j] - offsets[i], masks[i]])
        i = j
    if len(result) > 512:
        raise ValidationError("Use at most 512 styled passages.")
    return {"for": signature(text), "runs": result} if result else None


def style_task(store, task_id: int, project: str | None, kind: str, *, description: bool = False,
               phrase: str | None = None, expected=None) -> None:
    from .task_set import TaskSet

    with store.transaction():
        data = TaskSet(store)
        task = data.require(task_id, project)
        if expected is not None and expected.to_dict() != task.to_dict():
            raise ValidationError("This task changed. Reload it before formatting.")
        data.editing(task)
        text = task.description if description else task.text
        key = BODY if description else TITLE
        start, end = 0, len(text)
        if phrase is not None:
            if not phrase or text.count(phrase) != 1:
                raise ValidationError("Choose a phrase that appears exactly once.")
            start = text.index(phrase)
            end = start + len(phrase)
        value = applying(text, task.custom_fields.get(key), kind, start, end)
        if value:
            task.custom_fields[key] = value
            if description:
                task.custom_fields["zenUseDescription"] = True
        else:
            task.custom_fields.pop(key, None)
        data.save()
