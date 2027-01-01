"""Shared GUI colors and tooltip warning classification."""
from __future__ import annotations

import tkinter as tk

COLORS = {
    "bg": "#F6F3FB",
    "surface": "#FFFFFF",
    "surface_alt": "#EEE9F7",
    "input_bg": "#FCFAFF",
    "border": "#D8CDE9",
    "text": "#29243A",
    "muted": "#766D89",
    "accent": "#9474C8",
    "accent_hover": "#805FB8",
    "accent_soft": "#E5DDF4",
    "blue": "#BFD7F2",
    "navy": "#39334F",
    "gold": "#D7B45D",
    "success": "#2E6A4D",
    "warn": "#805812",
    "danger": "#B84F67",
    "danger_hover": "#A33F58",
    "skip": "#8B839A",
}


DANGER_TOOLTIP_COLORS = ("#FFF5F5", "#991B1B", "#DC2626")


def is_danger_tooltip(content: str, *, danger: bool = False) -> bool:
    return danger or content.lstrip().startswith("⚠")


DEFAULT_EXPLORER_BORDER_COLOR = COLORS["border"]
DEFAULT_EXPLORER_SURFACE_COLOR = COLORS["surface"]


def build_bordered_tree_frame(
    parent: tk.Misc,
    *,
    border_color: str = DEFAULT_EXPLORER_BORDER_COLOR,
    surface_color: str = DEFAULT_EXPLORER_SURFACE_COLOR,
) -> tk.Frame:
    """Wrap a Treeview and its scrollbars in a crisp 1px contrast-bordered tk.Frame."""
    frame = tk.Frame(
        parent,
        bg=surface_color,
        bd=0,
        highlightthickness=1,
        highlightbackground=border_color,
        highlightcolor=border_color,
    )
    frame.columnconfigure(0, weight=1)
    frame.rowconfigure(0, weight=1)
    return frame


def format_bytes(size: int) -> str:
    """Format byte counts concisely for Explorer tree columns and selection bars."""
    value = float(max(0, int(size)))
    for unit in ("B", "KiB", "MiB", "GiB"):
        if value < 1024.0 or unit == "GiB":
            return f"{int(value)} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024.0
    return f"{int(size)} B"
