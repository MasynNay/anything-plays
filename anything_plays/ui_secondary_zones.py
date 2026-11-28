"""Draw a separate normalized camera-zone layout for Color 2."""
import copy
import tkinter as tk
from tkinter import ttk, messagebox

from anything_plays.portable_profiles import make_bundle
from anything_plays.system_profiles import BUTTONS_BY_SYSTEM, default_for, DISABLED_MAPPING
from anything_plays.settings_defaults import DEFAULT


def drag_rectangle(start, end, width, height):
    """Convert a drag to a bounded normalized rectangle; reject tiny drags."""
    if width <= 0 or height <= 0:
        return None
    x0,x1 = sorted(max(0, min(1, x/width)) for x in (start[0], end[0]))
    y0,y1 = sorted(max(0, min(1, y/height)) for y in (start[1], end[1]))
    if x1-x0 < .025 or y1-y0 < .025 or (x1-x0)*(y1-y0) < .002:
        return None
    return [x0,y0,x1,y1]


def show_secondary_zones(app):
    if getattr(app, "_calibration_window", None) is not None:
        messagebox.showinfo("Secondary zones", "Finish calibration first.", parent=app.root)
        return
    existing = getattr(app, "_secondary_zones_window", None)
    if existing is not None and existing.winfo_exists():
        existing.lift()
        return existing
    system = app.system_key.get()
    names = BUTTONS_BY_SYSTEM[system]
    primary = {name: copy.deepcopy(app.cfg["zones"][name]) for name in names}
    working = copy.deepcopy(app.cfg.get("zones2", primary))
    window = tk.Toplevel(app.root)
    app._secondary_zones_window = window
    window.title("Independent secondary camera zones")
    window.transient(app.root)
    body = ttk.Frame(window, padding=14)
    body.pack(fill="both", expand=True)
    ttk.Label(body, text="Draw separate regions for Color 2").pack(anchor="w")
    ttk.Label(body, text="Select a zone and drag a rectangle. The primary layout "
              "is unchanged. Secondary zones do not activate Shuffle. "
              "Use the independent mappings editor to change actions.",
              wraplength=480).pack(anchor="w", pady=(4,8))
    independent = tk.BooleanVar(window, "zones2" in app.cfg)
    ttk.Checkbutton(body, text="Use independent secondary geometry",
                    variable=independent).pack(anchor="w")
    chosen = tk.StringVar(window, names[0])
    ttk.Combobox(body, textvariable=chosen, values=names,
                 state="readonly").pack(fill="x", pady=5)
    canvas = tk.Canvas(body, width=480, height=300, bg="#101a2a",
                       highlightthickness=0)
    canvas.pack(fill="both", expand=True)
    status = tk.StringVar(window, "")
    ttk.Label(body, textvariable=status, wraplength=480).pack(anchor="w", pady=5)
    start = None
    mapping = app.cfg.get("mapping2", app.cfg["mapping"])

    def dimensions():
        return max(1, canvas.winfo_width()), max(1, canvas.winfo_height())

    def paint(*_):
        canvas.delete("all")
        width,height = dimensions()
        for name, (a,b,c,d) in primary.items():
            canvas.create_rectangle(a*width,b*height,c*width,d*height,
                                    outline="#55768f", dash=(3,3))
        if independent.get():
            for name, (a,b,c,d) in working.items():
                action = mapping.get(name, name)
                selected = name == chosen.get()
                color = "#ff8be5" if selected else "#ac68be" if action != DISABLED_MAPPING else "#6b6470"
                canvas.create_rectangle(a*width,b*height,c*width,d*height,
                                        outline=color,width=3 if selected else 1)
                if (c-a)*width >= 30 and (d-b)*height >= 16:
                    canvas.create_text((a+c)*width/2,(b+d)*height/2,
                                       text=name,fill=color)
        status.set("Blue dashed: primary geometry. Magenta: secondary geometry." if independent.get()
                   else "Shared geometry: Color 2 follows the primary zones.")

    def begin(event):
        nonlocal start
        start = (event.x,event.y) if independent.get() else None

    def end(event):
        nonlocal start
        if start is None:
            return
        rectangle = drag_rectangle(start,(event.x,event.y),*dimensions())
        start = None
        if rectangle is None:
            status.set("Draw a larger rectangle.")
            return
        if independent.get() and chosen.get() in working:
            working[chosen.get()] = rectangle
            paint()

    def copy_primary():
        if app.system_key.get() == system:
            working.update({name:copy.deepcopy(app.cfg["zones"][name]) for name in names})
            independent.set(True)
            paint()

    def reset_grid():
        working.update({name:copy.deepcopy(default_for(system,DEFAULT)["zones"][name])
                        for name in names})
        independent.set(True)
        paint()

    def apply():
        if (app.system_key.get() != system
                or getattr(app, "_calibration_window", None) is not None):
            status.set("Console or calibration changed. Close and reopen.")
            return
        try:
            app.read_settings()
            profile = make_bundle(system,app.cfg)["profile"]
            if independent.get():
                profile["zones2"] = copy.deepcopy(working)
            else:
                profile.pop("zones2",None)
            if app.apply_portable_controls(system,profile):
                window.destroy()
        except (OSError,ValueError,TypeError,tk.TclError):
            status.set("Could not save geometry. Check controls and storage.")

    controls = ttk.Frame(body)
    controls.pack(fill="x")
    for label, command in (("Copy primary",copy_primary),("Reset grid",reset_grid),
                           ("Apply geometry",apply),("Cancel",window.destroy)):
        ttk.Button(controls,text=label,command=command).pack(side="left",padx=3)
    independent.trace_add("write",paint)
    chosen.trace_add("write",paint)
    canvas.bind("<Configure>",paint)
    canvas.bind("<ButtonPress-1>",begin)
    canvas.bind("<ButtonRelease-1>",end)
    window.bind("<Escape>",lambda _event:window.destroy())
    window.minsize(520,450)
    paint()
    return window
