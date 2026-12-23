"""Render one transient terminal line. The underlying list is already current."""

from dataclasses import dataclass
from time import monotonic

from rich.cells import cell_len
from rich.text import Text

from ..domain import Todo, TodoStatus
from ..presentation import MINT, MUTED, PEACH, SKY, fit, task_line

SPEEDS = {"Brisk": 0.60, "Natural": 1.0, "Unhurried": 1.30}


def task_action(before: Todo, after: Todo | None) -> str | None:
    if after is None:
        return "delete"
    if before.status == after.status:
        return None
    if after.completed:
        return "done"
    if after.status == TodoStatus.BLOCKED:
        return "blocked"
    return None


@dataclass(frozen=True)
class RowResponse:
    item: Todo
    position: int
    leaving: bool
    effect: str
    start: float
    speed: str = "Natural"

    @property
    def progress(self) -> float:
        duration = {"TV blink": 0.50, "Ash wash": 0.82, "Freeze": 0.72}.get(self.effect, 0.64)
        return min(1.0, max(0.0, (monotonic() - self.start) / (duration * SPEEDS[self.speed])))

    def render(self, width: int, id_width: int, elapsed: float) -> Text:
        width = max(0, width)
        row = task_line(self.item, width, id_width=id_width)
        amount = min(1.0, max(0.0, elapsed))
        if self.effect == "Freeze":
            row.stylize(f"bold {SKY} on #18364c" if amount < 0.78 else SKY)
            return row
        if not self.leaving and amount > 0.74:
            return row
        if self.effect == "TV blink":
            if amount < 0.26:
                row.stylize("dim")
                return row
            span = int(width * max(0, (0.86 - amount) / 0.60))
            glyph = "─" * (span // 2) + "·" + "─" * (span // 2) if amount < 0.89 else ""
            return fit(Text(glyph, f"bold {SKY}"), width, "center")
        if self.effect == "Ash wash":
            edge = int((width + 10) * max(0, (amount - 0.10) / 0.90))
            # Consume whole characters, including double-width glyphs.
            for offset, char in enumerate(row.plain):
                if edge <= 0:
                    break
                edge -= cell_len(char)
            else:
                offset = len(row)
            tail = row[offset:]
            gap = max(0, width - tail.cell_len)
            trail = " ·  ˙ ∙ ·"[-min(gap, 9) :] if gap and amount < 0.94 else ""
            return fit(Text.assemble((" " * max(0, gap - cell_len(trail)) + trail, PEACH), tail), width)
        if amount > 0.85:
            return Text(" " * width)
        row.stylize("dim " + MUTED if amount > 0.50 else MINT)
        return row
