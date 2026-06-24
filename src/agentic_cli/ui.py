from __future__ import annotations

import io
import shutil
import sys
import textwrap
from collections.abc import Iterable

from rich import box
from rich.console import Console, Group
from rich.live import Live
from rich.markdown import Markdown
from rich.panel import Panel
from rich.table import Table
from rich.text import Text


def terminal_width(default: int = 88, *, minimum: int = 60, maximum: int = 100) -> int:
    width = shutil.get_terminal_size(fallback=(default, 24)).columns
    return max(minimum, min(maximum, width))


def render_box(title: str, body: str | Iterable[str], *, width: int | None = None) -> str:
    if _rich_available():
        return _render_rich_panel(title, body, width=width)
    lines = _normalize_body(body)
    width = width or terminal_width()
    inner_width = max(20, width - 4)
    title_text = f" {title} "
    border = _top_border(title_text, inner_width)
    wrapped_lines = _wrap_lines(lines, inner_width)
    content = [_content_line(line, inner_width) for line in wrapped_lines] or [_content_line("", inner_width)]
    return "\n".join([border, *content, _bottom_border(inner_width)])


def render_key_values(title: str, pairs: Iterable[tuple[str, str]]) -> str:
    if _rich_available():
        width = terminal_width()
        console = _capture_console(width)
        table = Table.grid(expand=True, padding=(0, 1))
        table.add_column(style="bold cyan", no_wrap=True)
        table.add_column(style="white")
        for key, value in pairs:
            table.add_row(key, value)
        return _render_to_text(console, Panel(table, title=title, border_style="cyan", box=box.ROUNDED))
    lines = [f"{key}: {value}" for key, value in pairs]
    return render_box(title, lines)


def render_section(title: str, lines: Iterable[str]) -> str:
    if _rich_available():
        width = terminal_width()
        console = _capture_console(width)
        rendered_lines = [Text(f"• {line}", style="white") for line in lines]
        content = Group(*rendered_lines) if rendered_lines else Text("No items")
        return _render_to_text(console, Panel(content, title=title, border_style="cyan", box=box.ROUNDED))
    return render_box(title, list(lines))


def render_dashboard(
    title: str,
    body: str | Iterable[str],
    sections: Iterable[tuple[str, str | Iterable[str]]],
) -> str:
    if _rich_available():
        width = terminal_width()
        console = _capture_console(width)
        blocks = [Panel(_render_body_markup(body), title=title, border_style="magenta", box=box.ROUNDED)]
        for section_title, section_body in sections:
            blocks.append(
                Panel(
                    _render_body_markup(section_body),
                    title=section_title,
                    border_style="cyan",
                    box=box.ROUNDED,
                )
            )
        return _render_to_text(console, Group(*blocks))
    panels: list[str] = [render_box(title, body)]
    for section_title, body in sections:
        panels.append(render_box(section_title, body))
    return "\n".join(panels)


def truncate_text(
    text: str,
    *,
    max_chars: int = 2000,
    max_lines: int = 40,
) -> str:
    lines = text.splitlines() or [""]
    truncated = False
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        truncated = True
    result = "\n".join(lines)
    if len(result) > max_chars:
        result = result[:max_chars].rstrip()
        truncated = True
    if truncated:
        result = f"{result}\n...[truncated]"
    return result


def render_status_line(message: str) -> str:
    if _rich_available():
        width = terminal_width()
        console = _capture_console(width)
        return _render_to_text(console, Text(message, style="dim"))
    return message


class BoxStream:
    def __init__(self, title: str, *, width: int | None = None, stream=None) -> None:
        self.width = width or terminal_width()
        self.inner_width = max(20, self.width - 4)
        self.title = title
        self.stream = stream or sys.stdout
        self._started = False
        self._buffer = ""
        self._live: Live | None = None
        self._console = Console(
            file=self.stream,
            width=self.width,
            force_terminal=self.stream.isatty() if hasattr(self.stream, "isatty") else False,
            color_system="auto",
            highlight=False,
            soft_wrap=True,
        )

    def start(self, subtitle: str | None = None) -> None:
        if self._started:
            return
        self._buffer = subtitle or ""
        if self._console.is_terminal:
            self._live = Live(
                self._render_live_panel(),
                console=self._console,
                refresh_per_second=16,
                transient=False,
            )
            self._live.start()
        else:
            title_text = f" {self.title} "
            print(_top_border(title_text, self.inner_width), file=self.stream)
            if subtitle:
                for line in _wrap_lines([subtitle], self.inner_width):
                    print(_content_line(line, self.inner_width), file=self.stream)
            else:
                print(_content_line("", self.inner_width), file=self.stream)
        self._started = True

    def write(self, text: str) -> None:
        if not self._started:
            self.start()
        self._buffer += text
        if self._live is not None:
            self._live.update(self._render_live_panel(), refresh=True)
        else:
            self.stream.write(text)
            self.stream.flush()

    def finish(self) -> None:
        if not self._started:
            self.start()
        if self._live is not None:
            self._live.update(self._render_live_panel(), refresh=True)
            self._live.stop()
        else:
            self.stream.write("\n")
            print(_bottom_border(self.inner_width), file=self.stream)
            self.stream.flush()

    def _render_live_panel(self) -> Panel:
        return Panel(
            _render_markdown_body(self._buffer),
            title=self.title,
            border_style="magenta",
            box=box.ROUNDED,
        )


def _normalize_body(body: str | Iterable[str]) -> list[str]:
    if isinstance(body, str):
        return body.splitlines() or [""]
    return [str(line) for line in body]


def _top_border(title_text: str, inner_width: int) -> str:
    padding = max(0, inner_width - len(title_text))
    left = padding // 2
    right = padding - left
    return "+" + "-" * left + title_text + "-" * right + "+"


def _bottom_border(inner_width: int) -> str:
    return "+" + "-" * inner_width + "+"


def _content_line(text: str, inner_width: int) -> str:
    clipped = text[:inner_width]
    return "| " + clipped.ljust(inner_width) + " |"


def _wrap_lines(lines: list[str], inner_width: int) -> list[str]:
    wrapped: list[str] = []
    for line in lines:
        if not line:
            wrapped.append("")
            continue
        wrapped.extend(
            textwrap.wrap(
                line,
                width=inner_width,
                break_long_words=False,
                break_on_hyphens=False,
        )
            or [""]
        )
    return wrapped


def _rich_available() -> bool:
    return sys.stdout.isatty()


def _capture_console(width: int) -> Console:
    return Console(
        file=io.StringIO(),
        width=width,
        force_terminal=True,
        color_system="truecolor",
        highlight=False,
        soft_wrap=True,
    )


def _render_to_text(console: Console, renderable: object) -> str:
    console.print(renderable)
    return console.file.getvalue().rstrip()


def _render_rich_panel(title: str, body: str | Iterable[str], *, width: int | None = None) -> str:
    width = width or terminal_width()
    console = _capture_console(width)
    return _render_to_text(
        console,
        Panel(
            _render_body_markup(body),
            title=title,
            border_style="cyan",
            box=box.ROUNDED,
        ),
    )


def _render_body_markup(body: str | Iterable[str]) -> Group | Text:
    if isinstance(body, str):
        lines = body.splitlines() or [""]
    else:
        lines = [str(line) for line in body]
    rendered: list[Text] = []
    for line in lines:
        if not line:
            rendered.append(Text(""))
            continue
        rendered.append(Text(line, style="white"))
    return Group(*rendered) if rendered else Text("")


def _render_markdown_body(body: str) -> Markdown | Text:
    if not body.strip():
        return Text("")
    return Markdown(body, code_theme="monokai", hyperlinks=True)
