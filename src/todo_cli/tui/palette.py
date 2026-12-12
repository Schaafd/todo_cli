"""Use configured presets for Textual widgets, Rich spans and focus indicators."""

from functools import lru_cache

from rich.color import Color
from rich.segment import Segment
from rich.style import Style
from textual.filter import LineFilter

from ..theme import terminal_palette


def configured_filter(config):
    selected = terminal_palette(config)
    if selected is None:
        return None
    compiled, colors = selected
    palette = compiled.definition.palette
    groups = {
        palette.background: "#0e1624 #101827",
        palette.surface: "#111d2f #152236 #19273c #172337 #152841 #1a2a42 #162033",
        palette.surface_light: "#243955 #1b3843 #1b2e46 #28415c #223552 #365a6d #414868",
        palette.text_primary: "#e3ecfa #f0f0f0 #ffffff #d8e4f5 #a8fff2",
        palette.text_secondary: "#98acc7 #a5bad5 #abbed8 #adc2de #b0c1d8",
    }
    for mapped, originals in groups.items():
        colors.update({original: mapped for original in originals.split()})
    return PaletteFilter(colors, config.theme_high_contrast)


class PaletteFilter(LineFilter):
    def __init__(self, colors, high_contrast):
        super().__init__()
        self.colors = {Color.parse(k): Color.parse(v) for k, v in colors.items()}
        self.min_contrast = 7.0 if high_contrast else 4.5
        self.remap = lru_cache(maxsize=512)(self._remap)

    def _remap(self, style):
        from ..theme_engine.utils import readable_color

        if not style:
            return style
        foreground = self.colors.get(style.color, style.color)
        background = self.colors.get(style.bgcolor, style.bgcolor)
        if foreground and background and foreground.triplet and background.triplet:
            bg = background.triplet.hex
            foreground = Color.parse(readable_color(foreground.triplet.hex, bg, self.min_contrast))
        return style + Style(color=foreground, bgcolor=background)

    def apply(self, segments, background):
        return [Segment(text, self.remap(style), control) for text, style, control in segments]
