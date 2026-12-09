"""Read-only, interactive synthetic object controls without a camera or game."""
import tkinter as tk
from tkinter import ttk, messagebox

from anything_plays.control_playground import ControlPlayground
from anything_plays.system_profiles import BUTTONS_BY_SYSTEM, DISABLED_MAPPING
from anything_plays.systems import SYSTEMS


def snapshot_playground(app):
    """Read visible control values without calling read_settings or saving."""
    system = app.system_key.get()
    settings = dict(app.cfg)
    settings["mapping"] = {
        name: app.mapping_vars[name].get()
        for name in BUTTONS_BY_SYSTEM[system]
    }
    for name in ("color2_enabled", "color2_player", "shuffle_enabled", "camera_input_mode"):
        settings[name] = getattr(app, name).get()
    return ControlPlayground(system, settings,
                             embedded=bool(app.uses_embedded_emulator()))


def show_control_playground(app):
    existing = getattr(app, "_control_playground_window", None)
    if existing is not None:
        try:
            if existing.winfo_exists():
                existing.lift()
                existing.focus_set()
                return existing
        except tk.TclError:
            pass
    try:
        model = snapshot_playground(app)
    except (KeyError, TypeError, ValueError, tk.TclError):
        messagebox.showerror("Control playground",
                             "Check your current layout and mappings first.", parent=app.root)
        return None

    window = tk.Toplevel(app.root)
    app._control_playground_window = window
    window.title("Control playground · " + SYSTEMS[model.system].title)
    window.transient(app.root)
    window.geometry("680x570")
    window.minsize(510, 470)
    body = ttk.Frame(window, padding=14)
    body.pack(fill="both", expand=True)
    ttk.Label(body, text="Try your camera controls without a camera",
              font=("TkDefaultFont", 15, "bold")).pack(anchor="w")
    ttk.Label(body, text=(
        "Snapshot of this console's current layout. Click or drag a simulated "
        "object, or focus the board and move it with arrow keys. Each movement "
        "is one synthetic observation; Step repeats it. No game input is sent."
    ), wraplength=610, justify="left").pack(anchor="w", pady=(4,8))
    selected = tk.IntVar(window, value=0)
    controls = ttk.Frame(body)
    controls.pack(fill="x")
    ttk.Radiobutton(controls, text="Primary object", variable=selected,
                    value=0).pack(side="left", padx=(0,12))
    ttk.Radiobutton(controls, text="Secondary object", variable=selected,
                    value=1, state="normal" if model.secondary_enabled else "disabled").pack(side="left")
    ttk.Label(controls, text=f"Confirmation: {model.frames} observation(s)").pack(side="right")

    board = tk.Canvas(body, background="#102238", width=600, height=300,
                      highlightthickness=2, takefocus=True)
    board.pack(fill="both", expand=True, pady=(8,6))
    positions = [None, None]
    result = model.reset()
    observation = tk.StringVar(window, value="")
    explanation = tk.StringVar(window, value="")
    ttk.Label(body, textvariable=observation, wraplength=610,
              justify="left", font=("TkDefaultFont", 10, "bold")).pack(anchor="w")
    ttk.Label(body, textvariable=explanation, wraplength=610,
              justify="left").pack(anchor="w", pady=(3,4))

    def paint(*_):
        board.delete("all")
        w, h = max(1, board.winfo_width()), max(1, board.winfo_height())
        colors = ("#78e6af", "#f7a0ed")
        for color in (0, 1):
            if color == 1 and (not model.secondary_enabled or not model.separate_geometry):
                continue
            for name, (l,t,r,b) in model.geometry(color).items():
                mapping = model.mapping(color)
                if name == "Shuffle" and not model.profile.get("shuffle_enabled", True):
                    continue
                action = mapping.get(name, name)
                active = result.zones[color] == name or (
                    color == 0 and not model.separate_geometry and result.zones[1] == name)
                edge = colors[color] if active else "#637c91" if action != DISABLED_MAPPING else "#435366"
                board.create_rectangle(l*w,t*h,r*w,b*h,outline=edge,
                                       width=3 if active else 1,
                                       dash=(4,3) if color else ())
                if (r-l)*w > 30 and (b-t)*h > 20:
                    label = name if action == name else f"{name} → {action}"
                    board.create_text((l+r)*w/2,(t+b)*h/2,text=label,fill=edge,
                                      width=max(10,int((r-l)*w-8)))
        for i, point in enumerate(positions):
            if point is not None:
                x, y = point[0]*w, point[1]*h
                board.create_oval(x-10,y-10,x+10,y+10,fill=colors[i],outline="white",width=2)
                board.create_text(x,y,text=str(i+1),fill="#102238")
        if positions == [None,None]:
            board.create_text(w/2,h/2,text="Click a zone to place an object",
                              fill="white",font=("TkDefaultFont",12,"bold"))
        def label(keys):
            return ", ".join(keys) or "idle"
        observation.set(
            f"P1 candidate: {label(result.raw[0])}   |   P2 candidate: {label(result.raw[1])}\n"
            f"P1 confirmed: {label(result.confirmed[0])}   |   P2 confirmed: {label(result.confirmed[1])}"
        )
        notes = []
        if result.suppressed:
            notes.append("Synthetic overlap suppressed both detections.")
        if result.secondary_blocked:
            notes.append("Player 2 is unavailable for this console/backend.")
        if result.shuffle_seen:
            notes.append("Shuffle zone encountered; this preview never changes your layout.")
        if not model.separate_geometry and model.secondary_enabled:
            notes.append("Secondary target uses shared zone geometry.")
        if model.profile.get("camera_input_mode") == "Pulse (classic)":
            notes.append("Pulse duration and cooldown are not simulated.")
        explanation.set(" ".join(notes) or "This is a routing preview, not measured camera accuracy.")

    def advance():
        nonlocal result
        result = model.step(*positions)
        paint()

    def move(x, y):
        i = selected.get()
        if i == 1 and not model.secondary_enabled:
            return
        positions[i] = (min(.999,max(0,x)), min(.999,max(0,y)))
        advance()

    def place(event):
        board.focus_set()
        move(event.x/max(1,board.winfo_width()), event.y/max(1,board.winfo_height()))
        return "break"

    def arrow(event):
        dx, dy = {"Left":(-.05,0), "Right":(.05,0), "Up":(0,-.05),
                  "Down":(0,.05)}[event.keysym]
        x,y = positions[selected.get()] or (.5,.5)
        move(x+dx,y+dy)
        return "break"

    def clear_target():
        positions[selected.get()] = None
        advance()

    def reset():
        nonlocal result
        positions[:] = [None,None]
        result = model.reset()
        paint()

    def close():
        app._control_playground_window = None
        window.destroy()

    footer = ttk.Frame(body)
    footer.pack(fill="x", pady=(4,0))
    for text, cmd in (("Step observation", advance), ("Clear target", clear_target),
                      ("Reset", reset)):
        ttk.Button(footer, text=text, command=cmd).pack(side="left", padx=(0,5))
    def compare_scenarios():
        from anything_plays.ui_scenario_lab import show_scenario_lab
        show_scenario_lab(window,model)
    labs = ttk.Frame(body)
    labs.pack(fill="x", pady=(6,0))
    ttk.Button(labs,text="Scenario lab…",command=compare_scenarios).pack(side="left",padx=(0,5))
    def inspect_layout():
        from anything_plays.ui_layout_audit import show_layout_audit
        show_layout_audit(window,model,app=app)
    ttk.Button(labs,text="Layout inspector…",command=inspect_layout).pack(side="left",padx=(0,5))
    ttk.Button(footer, text="Close", command=close).pack(side="right")
    window.protocol("WM_DELETE_WINDOW", close)
    window.bind("<Escape>", lambda _event: close())
    board.bind("<Configure>", paint)
    board.bind("<Button-1>", place)
    board.bind("<B1-Motion>", place)
    for key in ("Left","Right","Up","Down"):
        board.bind(f"<{key}>", arrow)
    paint()
    return window
