"""Independent Color 2 tuning with an explicit read-only sample comparison."""
import tkinter as tk
from tkinter import ttk, messagebox

from anything_plays.portable_profiles import make_bundle
from anything_plays.secondary_detection import (
    sample_detection, secondary_detection, validate_secondary_detection,
)


def show_secondary_detection(app):
    if getattr(app, "_calibration_window", None) is not None:
        messagebox.showinfo("Secondary detection", "Finish calibration first.", parent=app.root)
        return
    existing = getattr(app, "_secondary_detection_window", None)
    if existing is not None and existing.winfo_exists():
        existing.lift()
        return existing
    system = app.system_key.get()

    def primary_values():
        return (max(1, min(90, int(app.tolerance.get()))),
                max(5, min(50000, int(app.min_area.get()))),
                16 if app.multi_fish_enabled.get() else 1)

    try:
        primary = primary_values()
        initial = secondary_detection(app.cfg, *primary)
    except (ValueError, TypeError, tk.TclError):
        messagebox.showinfo("Secondary detection", "Check primary detection values.", parent=app.root)
        return
    window = tk.Toplevel(app.root)
    app._secondary_detection_window = window
    window.title("Independent secondary detection")
    window.transient(app.root)
    window.minsize(450, 430)
    body = ttk.Frame(window, padding=16)
    body.pack(fill="both", expand=True)
    ttk.Label(body, text="Tune Color 2 independently").pack(anchor="w")
    ttk.Label(body, text="Use narrower color tolerance, a different minimum object "
              "area, or a separate target limit. Shared settings remain the default. "
              "The sample comparison does not send inputs or save images.",
              wraplength=420).pack(anchor="w", pady=(4,10))
    enabled = tk.BooleanVar(window, "secondary_detection" in app.cfg)
    ttk.Checkbutton(body, text="Use independent secondary detection",
                    variable=enabled).pack(anchor="w", pady=(0,8))
    fields = ttk.Frame(body)
    fields.pack(fill="x")
    fields.columnconfigure(1, weight=1)
    variables = {}
    widgets = []
    for row,(key,label,low,high,value) in enumerate((
        ("tolerance","Color tolerance",1,90,initial[0]),
        ("min_area","Minimum contour area (pixels²)",5,50000,initial[1]),
        ("max_targets","Maximum detected objects",1,16,initial[2]),
    )):
        ttk.Label(fields,text=label).grid(row=row,column=0,sticky="w",pady=5)
        var = tk.StringVar(window,str(value))
        variables[key] = var
        spin = ttk.Spinbox(fields,from_=low,to=high,textvariable=var,width=10)
        spin.grid(row=row,column=1,sticky="e",padx=5,pady=5)
        widgets.append(spin)
    inherited = tk.StringVar(window,"")
    ttk.Label(body,textvariable=inherited,wraplength=420).pack(anchor="w",pady=8)
    status = tk.StringVar(window,"Sample comparison is optional.")
    ttk.Label(body,textvariable=status,wraplength=420,justify="left").pack(
        fill="x",anchor="w",pady=8)

    def ready():
        return (app.system_key.get() == system
                and getattr(app,"_calibration_window",None) is None
                and not getattr(app,"_closing",False))

    def refresh(*_):
        for widget in widgets:
            widget.configure(state="normal" if enabled.get() else "disabled")
        try:
            tol,area,limit = primary_values()
            inherited.set(f"Primary now: tolerance {tol} · area {area} px² · up to {limit} objects")
        except (ValueError,TypeError,tk.TclError):
            inherited.set("Check primary detection values.")
        status.set("Settings not applied. Analyze sample to compare counts.")

    def copy_primary():
        if not ready():
            status.set("Console or calibration changed. Close and reopen.")
            return
        try:
            for key,value in zip(("tolerance","min_area","max_targets"),primary_values()):
                variables[key].set(str(value))
            enabled.set(True)
            refresh()
        except (ValueError,TypeError,tk.TclError):
            status.set("Check primary detection values.")

    def candidate():
        if enabled.get():
            return validate_secondary_detection({key:int(var.get()) for key,var in variables.items()})
        return dict(zip(("tolerance","min_area","max_targets"),primary_values()))

    def analyze():
        if not ready():
            status.set("Console or calibration changed. Close and reopen.")
            return
        try:
            report = sample_detection(app.frame,app.cfg["rgb"],
                app.cfg.get("rgb2",[255,30,180]),primary_values(),candidate(),
                guard=app.cfg.get("cross_color_guard") is True)
            status.set(
                f"Sample only · primary: {report['primary']}\n"
                f"Secondary with shared settings: {report['inherited_secondary']}\n"
                f"Secondary with proposed settings: {report['candidate_secondary']}\n"
                f"After current overlap guard: {report['primary_after_guard']} primary, "
                f"{report['candidate_after_guard']} secondary "
                f"({report['suppressed']} suppressed).\n"
                "Counts are not proof of correct object identity."
            )
        except Exception:
            # A malformed snapshot or optional OpenCV failure must not change
            # the current profile, controls or camera session.
            status.set("Could not analyze sample. Check camera/reference image and tuning values.")

    def apply():
        if not ready():
            status.set("Console or calibration changed. Close and reopen.")
            return
        try:
            proposed = candidate()
            app.read_settings()
            profile = make_bundle(system,app.cfg)["profile"]
            if enabled.get():
                profile["secondary_detection"] = proposed
            else:
                profile.pop("secondary_detection",None)
            if app.apply_portable_controls(system,profile):
                window.destroy()
        except (ValueError,TypeError,OSError,tk.TclError):
            status.set("Could not apply tuning. Check values and storage.")

    actions = ttk.Frame(body)
    actions.pack(fill="x",side="bottom")
    for i,(label,command) in enumerate((
        ("Copy primary",copy_primary),("Analyze sample",analyze),
        ("Apply tuning",apply),("Cancel",window.destroy),
    )):
        row,col = divmod(i,2)
        actions.columnconfigure(col,weight=1)
        ttk.Button(actions,text=label,command=command).grid(
            row=row,column=col,sticky="ew",padx=3,pady=3)
    enabled.trace_add("write",refresh)
    for variable in variables.values():
        variable.trace_add("write",refresh)
    window.bind("<Escape>",lambda _event:window.destroy())
    refresh()
    return window
