"""Futuristic dark theme for the application (ttk styles, colors, fonts, helpers)."""

import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

BG = "#0b0e14"
SURFACE = "#10141d"
CARD = "#151a26"
CARD_HOVER = "#1a2130"
BORDER = "#242d3f"
TEXT = "#e8f0ff"
MUTED = "#7c8aa5"
ACCENT = "#22d3ee"
ACCENT_HOVER = "#5fe3f7"
ACCENT_DIM = "#164e5c"
ACCENT2 = "#8b5cf6"
DANGER = "#f43f5e"
DANGER_HOVER = "#d13052"
SUCCESS = "#34d399"
NAV_ACTIVE = "#182334"

MONO_FAMILY = "DejaVu Sans Mono"
SANS_FAMILY = "DejaVu Sans"


def hex_to_rgb(color):
    color = color.lstrip("#")
    return tuple(int(color[i:i + 2], 16) for i in (0, 2, 4))


def _blend(color_a, color_b, t):
    """Blend two hex colors; t=0 returns color_a, t=1 returns color_b."""
    a, b = hex_to_rgb(color_a), hex_to_rgb(color_b)
    t = max(0.0, min(1.0, t))
    return "#%02x%02x%02x" % tuple(
        int(x + (y - x) * t) for x, y in zip(a, b)
    )


def gradient_banner(parent, painter=None, height=96):
    """Horizontal neon gradient canvas (violet -> background)."""
    canvas = tk.Canvas(parent, height=height, highlightthickness=0, bd=0, bg=BG)
    c1, c2 = hex_to_rgb(ACCENT2), hex_to_rgb(BG)

    def paint(_event=None):
        canvas.delete("all")
        width = canvas.winfo_width()
        if width < 2:
            return
        step = 3
        for x in range(0, width + step, step):
            t = min(1.0, x / max(width - 1, 1))
            color = "#%02x%02x%02x" % tuple(
                int(a + (b - a) * t) for a, b in zip(c1, c2)
            )
            canvas.create_line(x, 0, x + step, height, fill=color)
        if painter:
            painter(canvas, width, height)

    canvas.bind("<Configure>", paint)
    return canvas


def fade_in(window, steps=12, delay=22):
    """Smooth window fade-in at startup."""
    def step(i=0):
        try:
            window.attributes("-alpha", min(1.0, i / steps))
        except tk.TclError:
            return
        if i < steps:
            window.after(delay, step, i + 1)

    try:
        window.attributes("-alpha", 0.0)
    except tk.TclError:
        return
    window.after(10, step)


def slide_in(widget, start=26, steps=9, delay=12):
    """Slide a placed widget slightly to its final position."""
    def step(i=0):
        try:
            if i >= steps:
                widget.place_configure(x=0)
                return
            widget.place_configure(x=int(start * (1 - i / steps)))
            widget.after(delay, step, i + 1)
        except tk.TclError:
            return

    step()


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
              background=[("disabled", BORDER), ("pressed", BORDER), ("active", CARD_HOVER)],
              foreground=[("disabled", MUTED)])
    style.configure("Accent.TButton", background=ACCENT_DIM, foreground=ACCENT,
                    padding=(14, 7), borderwidth=1, bordercolor=ACCENT)
    style.map("Accent.TButton",
              background=[("disabled", BORDER), ("pressed", ACCENT),
                          ("active", ACCENT)],
              foreground=[("disabled", MUTED), ("active", "#04252b"),
                          ("pressed", "#04252b")])
    style.configure("Danger.TButton", background="#3a1420", foreground=DANGER,
                    padding=(14, 7), borderwidth=1, bordercolor=DANGER)
    style.map("Danger.TButton",
              background=[("disabled", BORDER), ("pressed", DANGER),
                          ("active", DANGER)],
              foreground=[("disabled", MUTED), ("active", "#2b060e"),
                          ("pressed", "#2b060e")])

    style.configure("TEntry", fieldbackground=SURFACE, foreground=TEXT,
                    insertcolor=ACCENT, bordercolor=BORDER, lightcolor=SURFACE,
                    darkcolor=SURFACE, padding=6)
    style.map("TEntry", bordercolor=[("focus", ACCENT)])
    style.configure("TCombobox", fieldbackground=SURFACE, background=CARD,
                    foreground=TEXT, arrowcolor=ACCENT, bordercolor=BORDER,
                    lightcolor=SURFACE, darkcolor=SURFACE, padding=5)
    style.map("TCombobox",
              fieldbackground=[("readonly", SURFACE)],
              bordercolor=[("focus", ACCENT)])
    root.option_add("*TCombobox*Listbox.background", CARD)
    root.option_add("*TCombobox*Listbox.foreground", TEXT)
    root.option_add("*TCombobox*Listbox.selectBackground", ACCENT)
    root.option_add("*TCombobox*Listbox.selectForeground", "#04252b")

    style.configure("Treeview", background=CARD, fieldbackground=CARD,
                    foreground=TEXT, rowheight=27, borderwidth=0)
    style.map("Treeview",
              background=[("selected", ACCENT_DIM)],
              foreground=[("selected", ACCENT)])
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

    style.configure("Indeterminate.Horizontal.TProgressbar", background=ACCENT,
                    troughcolor=SURFACE, bordercolor=SURFACE, lightcolor=ACCENT,
                    darkcolor=ACCENT, thickness=4)

    style.configure("Accent.Horizontal.TProgressbar", background=ACCENT,
                    troughcolor=CARD, bordercolor=CARD, lightcolor=ACCENT,
                    darkcolor=ACCENT, thickness=8)

    style.configure("Accent.TCheckbutton", background=CARD, foreground=TEXT,
                    focuscolor=ACCENT, padding=4)
    style.map("Accent.TCheckbutton",
              background=[("active", CARD)],
              indicatorcolor=[("selected", ACCENT), ("!selected", BORDER)])

    style.configure("Accent.Horizontal.TScale", background=CARD,
                    troughcolor=SURFACE, bordercolor=CARD, lightcolor=ACCENT,
                    darkcolor=ACCENT)
    style.map("Accent.Horizontal.TScale", background=[("active", CARD)])

    return style
