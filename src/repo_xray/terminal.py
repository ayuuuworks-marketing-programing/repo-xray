"""ASCII-only Rich rendering, including tree guides and repository names."""

from collections.abc import Iterable

from rich.console import Console, ConsoleOptions, ConsoleRenderable, RichCast
from rich.segment import Segment

_GUIDES = str.maketrans({"├": "+", "└": "\\", "─": "-", "│": "|"})


class AsciiConsole(Console):
    def render(
        self, renderable: ConsoleRenderable | RichCast | str, options: ConsoleOptions | None = None
    ) -> Iterable[Segment]:
        for segment in super().render(renderable, options):
            text = (
                segment.text.translate(_GUIDES).encode("ascii", "backslashreplace").decode("ascii")
            )
            yield Segment(text, segment.style, segment.control)
