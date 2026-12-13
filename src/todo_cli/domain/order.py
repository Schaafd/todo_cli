"""Manual task order shared with Task Zen's list and status columns."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence

    from .todo import Todo

ORDER = "zenOrder"
SPACE = 1_048_576
LIMIT = 8_000_000_000_000_000


def manual_key(task: Todo) -> tuple[int, int]:
    """Use the ID as the stable tie-breaker after edits on different devices."""
    rank = task.custom_fields.get(ORDER)
    if type(rank) is not int or abs(rank) > LIMIT:
        rank = min(task.id, 4_000_000_000) * SPACE
    return rank, task.id


def reordered(rows: Sequence[Todo], source: int, destination: int) -> list[tuple[Todo, int]]:
    """Change only the moving row unless the gap between two ranks is exhausted."""
    if source == destination or not 0 <= source < len(rows) or not 0 <= destination < len(rows):
        return []
    peers = list(rows)
    task = peers.pop(source)
    if destination == 0:
        rank = manual_key(peers[0])[0] - SPACE
    elif destination == len(peers):
        rank = manual_key(peers[-1])[0] + SPACE
    else:
        lower = manual_key(peers[destination - 1])[0]
        upper = manual_key(peers[destination])[0]
        rank = lower + (upper - lower) // 2 if upper - lower > 1 else LIMIT + 1
    if abs(rank) <= LIMIT:
        return [(task, rank)]
    peers.insert(destination, task)
    return [(row, i * SPACE) for i, row in enumerate(peers, 1) if manual_key(row)[0] != i * SPACE]
