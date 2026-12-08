"""Dark theme for the application (ttk styles, colors, fonts)."""

import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

BG = "#16181d"
SURFACE = "#1d212a"
CARD = "#232833"
BORDER = "#2e3542"
TEXT = "#e6e9ef"
MUTED = "#9aa3b2"
ACCENT = "#4f8cff"
ACCENT_HOVER = "#6b9dff"
DANGER = "#e05561"
DANGER_HOVER = "#c74651"
SUCCESS = "#3fb27f"

MONO_FAMILY = "DejaVu Sans Mono"
SANS_FAMILY = "DejaVu Sans"


def apply_theme(root):
    """Apply the dark theme to a root window (Tk or Toplevel)."""
    style = ttk_style(root)
    root.configure(bg=BG)
    return style


def ttk_style(root):
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    base = tkfont.nametofont("TkDefaultFont")
    base.configure(family=SANS_FAMILY, size=10)
    heading = tkfont.nametofont("TkHeadingFont")
    heading.configure(family=SANS_FAMILY, size=10, weight="bold")
    text_font = tkfont.nametofont("TkTextFont")
    text_font.configure(family=SANS_FAMILY, size=10)

    style.configure(".", background=BG, foreground=TEXT, font=base, borderwidth=0)

    style.configure("TFrame", background=BG)
    style.configure("Card.TFrame", background=CARD)
    style.configure("Header.TFrame", background=SURFACE)

    style.configure("TLabel", background=BG, foreground=TEXT)
    style.configure("Card.TLabel", background=CARD, foreground=TEXT)
    style.configure("Muted.TLabel", background=BG, foreground=MUTED)
    style.configure("CardMuted.TLabel", background=CARD, foreground=MUTED)
    style.configure("HeaderMuted.TLabel", background=SURFACE, foreground=MUTED)
    style.configure("Title.TLabel", background=BG, foreground=TEXT,
                    font=(SANS_FAMILY, 18, "bold"))
    style.configure("Header.TLabel", background=SURFACE, foreground=TEXT,
                    font=(SANS_FAMILY, 13, "bold"))
    style.configure("H2.TLabel", background=BG, foreground=TEXT,
                    font=(SANS_FAMILY, 12, "bold"))
    style.configure("CardTitle.TLabel", background=CARD, foreground=TEXT,
                    font=(SANS_FAMILY, 11, "bold"))

    style.configure("TButton", background=CARD, foreground=TEXT,
                    padding=(12, 6), focusthickness=1, focuscolor=ACCENT)
    style.map("TButton",
              background=[("disabled", BORDER), ("pressed", BORDER), ("active", BORDER)],
              foreground=[("disabled", MUTED)])
    style.configure("Accent.TButton", background=ACCENT, foreground="#ffffff",
                    padding=(14, 7))
    style.map("Accent.TButton",
              background=[("disabled", BORDER), ("pressed", ACCENT),
                          ("active", ACCENT_HOVER)],
              foreground=[("disabled", MUTED)])
    style.configure("Danger.TButton", background=DANGER, foreground="#ffffff",
                    padding=(14, 7))
    style.map("Danger.TButton",
              background=[("disabled", BORDER), ("pressed", DANGER),
                          ("active", DANGER_HOVER)],
              foreground=[("disabled", MUTED)])

    style.configure("TEntry", fieldbackground=SURFACE, foreground=TEXT,
                    insertcolor=TEXT, bordercolor=BORDER, lightcolor=SURFACE,
                    darkcolor=SURFACE, padding=6)
    style.map("TEntry", bordercolor=[("focus", ACCENT)])
    style.configure("TCombobox", fieldbackground=SURFACE, background=CARD,
                    foreground=TEXT, arrowcolor=TEXT, bordercolor=BORDER,
                    lightcolor=SURFACE, darkcolor=SURFACE, padding=5)
    style.map("TCombobox",
              fieldbackground=[("readonly", SURFACE)],
              bordercolor=[("focus", ACCENT)])
    root.option_add("*TCombobox*Listbox.background", CARD)
    root.option_add("*TCombobox*Listbox.foreground", TEXT)
    root.option_add("*TCombobox*Listbox.selectBackground", ACCENT)
    root.option_add("*TCombobox*Listbox.selectForeground", "#ffffff")

    style.configure("Treeview", background=CARD, fieldbackground=CARD,
                    foreground=TEXT, rowheight=26, borderwidth=0)
    style.map("Treeview",
              background=[("selected", ACCENT)],
              foreground=[("selected", "#ffffff")])
    style.configure("Treeview.Heading", background=SURFACE, foreground=MUTED,
                    borderwidth=0, font=(SANS_FAMILY, 9, "bold"))
    style.map("Treeview.Heading", background=[("active", SURFACE)])

    style.configure("TLabelframe", background=BG, bordercolor=BORDER)
    style.configure("TLabelframe.Label", background=BG, foreground=MUTED,
                    font=(SANS_FAMILY, 9, "bold"))

    for name in ("Vertical.TScrollbar", "Horizontal.TScrollbar"):
        style.configure(name, background=CARD, troughcolor=BG, bordercolor=BG,
                        arrowcolor=MUTED)
        style.map(name, background=[("active", BORDER), ("pressed", ACCENT)])

    style.configure("TPanedwindow", background=BG)
    try:
        style.configure("TPanedwindow", sashthickness=6)
    except tk.TclError:
        pass

    return style
