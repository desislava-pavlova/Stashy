"""The control window: the mascot, a line of text, Open and Quit, in
Stashy's colours, light unless switched to dark. Tk has no
rounded buttons, so their shapes are drawn here, pixel by pixel."""

import ctypes
import math
import sys
import tkinter as tk


# The same values as the two token blocks in stashy.css.
LIGHT = {
    "bg": "#faf6f0", "ink": "#2b231f", "muted": "#76695f", "line": "#eadfd3",
    "quiet": "#ffffff", "quiet_hover": "#f3ece3",
    "acorn": "#b54e17", "acorn_hover": "#9c4212", "on_acorn": "#ffffff",
}  # fmt: skip
DARK = {
    "bg": "#1f1a17", "ink": "#f2eae2", "muted": "#b1a498", "line": "#4a3e36",
    "quiet": "#29231f", "quiet_hover": "#372e28",
    "acorn": "#f0894a", "acorn_hover": "#f6a26f", "on_acorn": "#1d120b",
}  # fmt: skip
FONT = "Segoe UI"


def sharpen_text():
    """Without this Windows stretches the window on a scaled screen,
    which blurs it. Must run before the first window is made."""
    if sys.platform == "win32":
        ctypes.windll.shcore.SetProcessDpiAwareness(1)


def color_title_bar(window, colors, dark):
    window.update_idletasks()
    handle = ctypes.windll.user32.GetParent(window.winfo_id())

    def set_attribute(number, value):
        number_value = ctypes.c_int(value)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(
            handle, number, ctypes.byref(number_value), ctypes.sizeof(number_value)
        )

    def bgr(color):
        return int(color[5:7] + color[3:5] + color[1:3], 16)

    # 20: dark title bar. 35 and 36: its colour and text (Windows 11;
    # older versions ignore them).
    set_attribute(20, int(dark))
    set_attribute(35, bgr(colors["bg"]))
    set_attribute(36, bgr(colors["ink"]))


def _rgb(color):
    return [int(color[i : i + 2], 16) for i in (1, 3, 5)]


def _mix(under, over, amount):
    return [round(u + (o - u) * amount) for u, o in zip(under, over, strict=True)]


def rounded_image(width, height, radius, fill, border, border_width, behind):
    """A rounded rectangle with smooth edges: each pixel is blended by
    how far inside the shape its centre is."""
    fill, border, behind = _rgb(fill), _rgb(border), _rgb(behind)
    rows = []
    for y in range(height):
        row = []
        for x in range(width):
            dx = max(radius - (x + 0.5), 0, (x + 0.5) - (width - radius))
            dy = max(radius - (y + 0.5), 0, (y + 0.5) - (height - radius))
            if dx or dy:
                inside = radius - math.hypot(dx, dy)
            else:
                inside = min(x + 0.5, width - x - 0.5, y + 0.5, height - y - 0.5)
            color = _mix(border, fill, min(max(inside - border_width + 0.5, 0), 1))
            color = _mix(behind, color, min(max(inside + 0.5, 0), 1))
            row.append("#{:02x}{:02x}{:02x}".format(*color))
        rows.append("{" + " ".join(row) + "}")
    image = tk.PhotoImage(width=width, height=height)
    image.put(" ".join(rows))
    return image


class Button(tk.Canvas):
    """A rounded button that answers the mouse, Tab, Enter and Space."""

    def __init__(
        self, parent, text, command, width, scale, colors, primary=False, height=38, size=10
    ):
        width, height = round(width * scale), round(height * scale)
        super().__init__(
            parent, width=width, height=height, bg=colors["bg"],
            highlightthickness=0, cursor="hand2", takefocus=True,
        )  # fmt: skip
        fill = colors["acorn" if primary else "quiet"]
        hover = colors["acorn_hover" if primary else "quiet_hover"]
        edge = fill if primary else colors["line"]
        hover_edge = hover if primary else colors["line"]
        radius, thin, ring = round(10 * scale), max(1, round(scale)), max(2, round(2 * scale))

        def shape(inner, border, border_width):
            return rounded_image(width, height, radius, inner, border, border_width, colors["bg"])

        self.normal = shape(fill, edge, thin)
        self.hover = shape(hover, hover_edge, thin)
        self.focused = shape(fill, colors["ink"], ring)
        self.background = self.create_image(0, 0, image=self.normal, anchor="nw")
        self.create_text(
            width / 2, height / 2, text=text, font=(FONT, size, "bold"),
            fill=colors["on_acorn" if primary else "ink"],
        )  # fmt: skip
        self.command = command
        self.bind("<Enter>", lambda event: self._show(self.hover))
        self.bind("<Leave>", lambda event: self._show(self._resting()))
        self.bind("<FocusIn>", lambda event: self._show(self.focused))
        self.bind("<FocusOut>", lambda event: self._show(self.normal))
        self.bind("<ButtonRelease-1>", self._click)
        self.bind("<Return>", lambda event: self.command())
        self.bind("<space>", lambda event: self.command())

    def _resting(self):
        return self.focused if self.focus_get() is self else self.normal

    def _show(self, image):
        self.itemconfigure(self.background, image=image)

    def _click(self, event):
        if 0 <= event.x < self.winfo_width() and 0 <= event.y < self.winfo_height():
            self.command()


def build(picture, open_stashy, choice_file):
    """The window, ready for mainloop(). It opens light; the switch in
    the corner changes that, and choice_file remembers it."""
    sharpen_text()
    window = tk.Tk()
    window.withdraw()
    scale = window.winfo_fpixels("1i") / 96
    window.title("Stashy")
    window.resizable(False, False)
    image = None
    if picture.exists():
        image = tk.PhotoImage(file=picture)
        window.iconphoto(True, image)
        # Tk resizes by whole steps only: quarters are fine enough.
        image = image.zoom(max(1, round(scale * 4))).subsample(8)
    window.picture = image

    def switch(dark):
        choice_file.write_text("dark" if dark else "light", encoding="utf-8")
        draw(dark)

    def draw(dark):
        for child in window.winfo_children():
            child.destroy()
        colors = DARK if dark else LIGHT
        window.configure(bg=colors["bg"])
        frame = tk.Frame(window, bg=colors["bg"], padx=round(44 * scale), pady=round(26 * scale))
        frame.pack()

        def label(text, size, color, weight="normal", **pack):
            tk.Label(
                frame, text=text, font=(FONT, size, weight), bg=colors["bg"], fg=colors[color]
            ).pack(**pack)

        if image:
            tk.Label(frame, image=image, bg=colors["bg"]).pack()
        label("Stashy is running", 16, "ink", "bold", pady=(round(12 * scale), 0))
        label("It opens in your browser. Quit stops it.", 10, "muted", pady=(round(2 * scale), 0))
        buttons = tk.Frame(frame, bg=colors["bg"])
        buttons.pack(pady=(round(20 * scale), 0))
        gap = round(5 * scale)
        Button(buttons, "Open Stashy", open_stashy, 132, scale, colors, primary=True).pack(
            side="left", padx=gap
        )
        Button(buttons, "Quit", window.destroy, 96, scale, colors).pack(side="left", padx=gap)
        window.switch = Button(
            window,
            "\u2600 Light" if dark else "\u263e Dark",
            lambda: switch(not dark),
            72, scale, colors, height=28, size=9,
        )  # fmt: skip
        window.switch.place(relx=1, x=-round(10 * scale), y=round(10 * scale), anchor="ne")
        color_title_bar(window, colors, dark)

    draw(choice_file.exists() and choice_file.read_text(encoding="utf-8") == "dark")
    window.deiconify()
    return window
