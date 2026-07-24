"""
Shared Rich presentation layer for the whole CLI.
Every module should print through here instead of bare print()/tabulate,
so the app has one consistent visual language: a warm "shelter" theme
(amber/teal/green), boxed panels, tables, and styled prompts.
"""

from rich.console import Console
from rich.theme import Theme
from rich.table import Table
from rich.panel import Panel
from rich.text import Text
from rich.prompt import Prompt, Confirm
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.align import Align
from rich.rule import Rule
from rich.markdown import Markdown
from rich import box

THEME = Theme({
    "brand": "bold sea_green3",
    "title": "bold spring_green1",
    "subtitle": "grey70",
    "accent": "bold gold3",
    "ok": "bold green3",
    "warn": "bold orange3",
    "error": "bold red3",
    "info": "bold cyan3",
    "muted": "grey58",
    "field": "bold khaki3",
    "value": "white",
})

console = Console(theme=THEME)

PAW = "🐾"


# ---------------------------------------------------------------------
# Banners / headers
# ---------------------------------------------------------------------

def app_banner():
    console.clear()
    title = Text("PET ADOPTION & RESCUE MANAGEMENT SYSTEM", style="title", justify="center")
    sub = Text(f"{PAW}  find them a home  {PAW}", style="subtitle", justify="center")
    console.print(Panel(Align.center(Text.assemble(title, "\n", sub)),
                         border_style="brand", box=box.DOUBLE, padding=(1, 4)))


def header(text, style="title", icon=PAW):
    console.print()
    console.rule(f"[{style}]{icon} {text} {icon}[/{style}]", style="brand")


def section(text):
    console.print(Rule(f"[accent]{text}[/accent]", style="grey42", align="left"))


# ---------------------------------------------------------------------
# Messages
# ---------------------------------------------------------------------

def success(msg):
    console.print(f"[ok]✔ {msg}[/ok]")


def error(msg):
    console.print(f"[error]✘ {msg}[/error]")


def warn(msg):
    console.print(f"[warn]⚠ {msg}[/warn]")


def info(msg):
    console.print(f"[info]ℹ {msg}[/info]")


# ---------------------------------------------------------------------
# Menus
# ---------------------------------------------------------------------

def menu(title, options, subtitle=None):
    """options: list of (key, label) tuples. Returns the chosen key (stripped)."""
    header(title)
    if subtitle:
        console.print(f"[subtitle]{subtitle}[/subtitle]\n")

    table = Table(show_header=False, box=box.SIMPLE_HEAD, pad_edge=False,
                  border_style="grey35")
    table.add_column(style="accent", justify="right", width=4)
    table.add_column(style="value")
    for key, label in options:
        table.add_row(f"{key}", label)
    console.print(table)
    console.print()
    return Prompt.ask("[field]Select an option[/field]").strip()


def ask(prompt_text, password=False, default=None):
    return Prompt.ask(f"[field]{prompt_text}[/field]", password=password, default=default)


def confirm(prompt_text, default=False):
    return Confirm.ask(f"[field]{prompt_text}[/field]", default=default)


def pause(msg="Press Enter to continue..."):
    console.input(f"\n[muted]{msg}[/muted]")


# ---------------------------------------------------------------------
# Tables
# ---------------------------------------------------------------------

def table(headers, rows, title=None, empty_msg="No records found."):
    if not rows:
        warn(empty_msg)
        return
    t = Table(title=title, box=box.ROUNDED, border_style="grey42",
              header_style="bold brand", title_style="title", show_lines=False)
    for h in headers:
        t.add_column(str(h))
    for row in rows:
        t.add_row(*[("-" if c is None else str(c)) for c in row])
    console.print(t)


def key_value_panel(pairs, title=None):
    t = Table(show_header=False, box=box.SIMPLE, pad_edge=False)
    t.add_column(style="field", justify="right")
    t.add_column(style="value")
    for k, v in pairs:
        t.add_row(k, "-" if v is None else str(v))
    console.print(Panel(t, title=title, border_style="brand", box=box.ROUNDED))


def panel(text, title=None, style="brand"):
    console.print(Panel(text, title=title, border_style=style, box=box.ROUNDED))


def spinner(message):
    """Usage: with ui.spinner('Working...'): do_thing()"""
    return Progress(
        SpinnerColumn(style="brand"),
        TextColumn(f"[muted]{message}[/muted]"),
        console=console,
        transient=True,
    )


def markdown(text):
    console.print(Markdown(text))
