"""A synthetic click-to-place board for composing movement recipe rows."""
import tkinter as tk
from tkinter import ttk

from anything_plays.movement_recipes import board_position, append_observation, MAX_RECIPE_CHARS


def build_movement_board(parent, field, message):
    """Build editor controls; no camera, live inputs, profiles or disk access."""
    panel = ttk.LabelFrame(parent, text="Place synthetic targets", padding=6)
    panel.pack(fill="x", pady=(0, 6))
    selected = tk.IntVar(panel, value=0)
    repeat = tk.StringVar(panel, value="5")
    points = [None, None]
    colors = ("#3b82f6", "#db2777")
    controls = ttk.Frame(panel)
    controls.pack(fill="x")
    for index, title in enumerate(("Color 1", "Color 2")):
        ttk.Radiobutton(controls, text=title, variable=selected,
                        value=index).pack(side="left")
    canvas = tk.Canvas(panel, height=150, background="#142338",
                       highlightthickness=0, takefocus=True)
    canvas.pack(fill="x", pady=4)
    status = tk.StringVar(panel)
    ttk.Label(panel, textvariable=status, wraplength=470).pack(anchor="w")

    def paint(_event=None):
        width, height = canvas.winfo_width(), canvas.winfo_height()
        canvas.delete("all")
        for fraction in (1/3, 2/3):
            canvas.create_line(width*fraction, 0, width*fraction, height,
                               fill="#53657a", dash=(3, 3))
            canvas.create_line(0, height*fraction, width, height*fraction,
                               fill="#53657a", dash=(3, 3))
        for index, point in enumerate(points):
            if point is None:
                continue
            x, y = point[0]*width, point[1]*height
            radius = 10 if index == 0 else 14
            canvas.create_oval(x-radius, y-radius, x+radius, y+radius,
                               outline=colors[index], width=3)
            canvas.create_text(x, y, text=str(index+1), fill="white")
        status.set("  ·  ".join(
            f"Color {i+1}: " + ("absent" if p is None else f"{p[0]:.3f}, {p[1]:.3f}")
            for i, p in enumerate(points)))

    def place(event):
        try:
            point = board_position(event.x, event.y, canvas.winfo_width(),
                                   canvas.winfo_height())
        except ValueError:
            return
        points[selected.get()] = point
        paint()

    def nudge(event):
        index = selected.get()
        x, y = points[index] or (.5, .5)
        dx, dy = {"Left": (-.02, 0), "Right": (.02, 0),
                  "Up": (0, -.02), "Down": (0, .02)}[event.keysym]
        points[index] = (min(.999, max(0., x+dx)), min(.999, max(0., y+dy)))
        paint()
        return "break"

    def clear():
        points[selected.get()] = None
        paint()

    def append():
        count = repeat.get().strip()
        try:
            if not count.isascii() or not count.isdecimal() or len(count) > 2:
                raise ValueError("Repeat must be 1–64.")
            size = field.count("1.0", "end-1c", "chars")
            if size and size[0] > MAX_RECIPE_CHARS:
                raise ValueError("Recipe exceeds its text limit.")
            text = field.get("1.0", "end-1c")
            new_text = append_observation(text, *points, int(count))
        except ValueError as exc:
            message.set(str(exc))
            return
        field.delete("1.0", "end")
        field.insert("1.0", new_text)
        field.see("end")
        message.set("Observation added. Use recipe to validate and replay.")

    ttk.Button(controls, text="Remove target", command=clear).pack(side="right")
    footer = ttk.Frame(panel)
    footer.pack(fill="x", pady=(4, 0))
    ttk.Label(footer, text="Repeat").pack(side="left")
    ttk.Spinbox(footer, from_=1, to=64, width=5, textvariable=repeat).pack(side="left", padx=4)
    ttk.Button(footer, text="Append observation", command=append).pack(side="right")
    ttk.Label(panel, text="Click to place, or focus the board and use arrow keys. "
              "Remove both targets to add an idle observation.",
              wraplength=470).pack(anchor="w", pady=(4, 0))
    canvas.bind("<Configure>", paint)
    canvas.bind("<Button-1>", place)
    for key in ("Left", "Right", "Up", "Down"):
        canvas.bind(f"<{key}>", nudge)
    paint()
    return panel
