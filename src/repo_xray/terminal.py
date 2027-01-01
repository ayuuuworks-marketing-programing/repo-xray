"""ASCII-only Rich rendering, including tree guides and repository names."""

from collections.abc import Iterable

from rich.console import Console, ConsoleOptions, ConsoleRenderable, RichCast
from rich.segment import Segment

_GUIDES = str.maketrans({"├": "+", "└": "\\", "─": "-", "│": "|", "━": "-", "╸": "-", "╺": "-"})


def ascii_text(text: str) -> str:
    """Escape non-ASCII characters without changing existing ASCII escapes."""
    return text.encode("ascii", "backslashreplace").decode("ascii")


class AsciiConsole(Console):
    def render(
        self, renderable: ConsoleRenderable | RichCast | str, options: ConsoleOptions | None = None
    ) -> Iterable[Segment]:
        for segment in super().render(renderable, options):
            text = ascii_text(segment.text.translate(_GUIDES))
            yield Segment(text, segment.style, segment.control)
