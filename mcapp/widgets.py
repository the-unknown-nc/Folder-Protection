"""Custom dark-blue UI widgets: toggle switch, circular progress, bar chart.

Pure-Tkinter widgets in the style of the design reference: dark surfaces,
light-blue accents, rounded shapes.
"""

import tkinter as tk

from . import theme


class Toggle(tk.Canvas):
    """Switch widget (on/off) with a sliding blue knob."""

    def __init__(self, master, command=None, initial=False, **kwargs):
        super().__init__(master, width=46, height=24, highlightthickness=0,
                         bd=0, bg=master["bg"], cursor="hand2", **kwargs)
        self.command = command
        self.value = bool(initial)
        self._anim = 1.0 if self.value else 0.0
        self.bind("<Button-1>", self._clicked)

    def _clicked(self, _event=None):
        self.value = not self.value
        self._animate()
        if self.command:
            self.command()

    def set(self, value):
        self.value = bool(value)
        self._anim = 1.0 if self.value else 0.0
        self._draw()

    def _animate(self, steps=6):
        target = 1.0 if self.value else 0.0
        self._anim += (target - self._anim) / steps
        if abs(target - self._anim) < 0.02:
            self._anim = target
            self._draw()
            return
        self._draw()
        self.after(16, self._animate)

    def _draw(self):
        self.delete("all")
        on = self._anim
        track = theme._blend(theme.BORDER, theme.ACCENT, on)
        self.create_oval(2, 2, 44, 22, fill=track, outline="")
        x = 4 + on * 22
        self.create_oval(x, 4, x + 16, 20, fill=theme.TEXT, outline="")

    def get(self):
        return self.value


class CircularProgress(tk.Canvas):
    """Circular progress ring (blue arc) with a centered value and label."""

    def __init__(self, master, value=0.0, label="", size=110, **kwargs):
        super().__init__(master, width=size, height=size, highlightthickness=0,
                         bd=0, bg=master["bg"], **kwargs)
        self.size = size
        self.label = label
        self.set(value)

    def set(self, value, label=None):
        value = max(0.0, min(1.0, float(value)))
        self.delete("all")
        s = self.size
        m = 8
        self.create_oval(m, m, s - m, s - m, outline=theme.BORDER, width=8)
        if value > 0.01:
            self.create_arc(m, m, s - m, s - m, start=90, extent=-360 * value,
                            style="arc", outline=theme.ACCENT, width=8)
        self.create_text(s / 2, s / 2 - 6, text=f"{int(round(value * 100))}%",
                         fill=theme.TEXT, font=(theme.SANS_FAMILY, 13, "bold"))
        self.create_text(s / 2, s / 2 + 14, text=self.label if label is None else label,
                         fill=theme.MUTED, font=(theme.SANS_FAMILY, 7, "bold"))


class BarChart(tk.Canvas):
    """Vertical bar chart: [(label, value, color), ...]."""

    def __init__(self, master, data=(), height=120, **kwargs):
        super().__init__(master, height=height, highlightthickness=0, bd=0,
                         bg=master["bg"], **kwargs)
        self.data = list(data)
        self.bind("<Configure>", lambda _e: self.redraw())
        self.redraw()

    def set_data(self, data):
        self.data = list(data)
        self.redraw()

    def redraw(self):
        self.delete("all")
        width = max(self.winfo_width(), 200)
        height = max(self.winfo_height(), 80)
        if not self.data:
            self.create_text(width / 2, height / 2, text="No data yet",
                             fill=theme.MUTED, font=(theme.SANS_FAMILY, 8))
            return
        top, bottom = 18, height - 22
        max_value = max((v for _l, v, _c in self.data), default=0) or 1
        slot = width / len(self.data)
        bar_w = min(46, slot * 0.5)
        for index, (label, value, color) in enumerate(self.data):
            cx = slot * index + slot / 2
            h = (value / max_value) * (bottom - top)
            self.create_rectangle(cx - bar_w / 2, bottom - h, cx + bar_w / 2,
                                  bottom, fill=color, outline="")
            self.create_text(cx, bottom - h - 9, text=str(value),
                             fill=theme.TEXT, font=(theme.SANS_FAMILY, 8, "bold"))
            self.create_text(cx, bottom + 10, text=label, fill=theme.MUTED,
                             font=(theme.SANS_FAMILY, 7))
        self.create_line(6, bottom, width - 6, bottom, fill=theme.BORDER)
