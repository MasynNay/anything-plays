"""Optional independent mappings for the second tracked color."""
import tkinter as tk
from tkinter import ttk, messagebox

from anything_plays.portable_profiles import make_bundle
from anything_plays.system_profiles import BUTTONS_BY_SYSTEM, DISABLED_MAPPING
from anything_plays.systems import SYSTEMS


def show_secondary_mapping(app):
    """Use the existing confirmed profile transaction and Undo import."""
    if getattr(app, "_calibration_window", None) is not None:
        messagebox.showinfo("Secondary mappings", "Finish calibration first.",
                            parent=app.root)
        return
    existing = getattr(app, "_secondary_mapping_window", None)
    if existing is not None and existing.winfo_exists():
        existing.lift()
        return existing
    system = app.system_key.get()
    names = BUTTONS_BY_SYSTEM[system]
    primary = {name: app.mapping_vars[name].get() for name in names}
    previous = app.cfg.get("mapping2", primary)
    window = tk.Toplevel(app.root)
    app._secondary_mapping_window = window
    window.title("Secondary mappings · " + SYSTEMS[system].title)
    window.transient(app.root)
    body = ttk.Frame(window, padding=16)
    body.pack(fill="both", expand=True)
    ttk.Label(body, text="Independent secondary object controls").pack(anchor="w")
    ttk.Label(body, text="Both colors use the same zone geometry. Choose a different "
              "action for Color 2 in each zone, or inherit Color 1. Your player "
              "selection still determines which controller receives Color 2.",
              wraplength=460).pack(anchor="w", pady=(4, 10))
    independent = tk.BooleanVar(window, "mapping2" in app.cfg)
    ttk.Checkbutton(body, text="Use independent secondary mappings",
                    variable=independent).pack(anchor="w", pady=(0, 8))
    table = ttk.Frame(body)
    table.pack(fill="x")
    for i, title in enumerate(("Camera zone", "Primary action", "Secondary action")):
        ttk.Label(table, text=title).grid(row=0, column=i, padx=5, sticky="w")
    variables = {}
    boxes = []
    for i, name in enumerate(names, 1):
        ttk.Label(table, text=name).grid(row=i, column=0, sticky="w", padx=5)
        ttk.Label(table, text=primary[name]).grid(row=i, column=1, sticky="w", padx=5)
        variable = tk.StringVar(window, previous.get(name, primary[name]))
        variables[name] = variable
        combo = ttk.Combobox(table, textvariable=variable, state="readonly",
                            values=(DISABLED_MAPPING, *names), width=16)
        combo.grid(row=i, column=2, sticky="ew", padx=5, pady=2)
        boxes.append(combo)

    def sync(*_):
        for box in boxes:
            box.configure(state="readonly" if independent.get() else "disabled")

    independent.trace_add("write", sync)
    sync()
    status = tk.StringVar(window, "")
    ttk.Label(body, textvariable=status, wraplength=460).pack(anchor="w", pady=6)

    def reset():
        if app.system_key.get() != system:
            return
        for name, var in variables.items():
            var.set(app.mapping_vars[name].get())
        independent.set(True)

    def apply():
        if (app.system_key.get() != system
                or getattr(app, "_calibration_window", None) is not None):
            status.set("Console or calibration changed. Close and reopen.")
            return
        try:
            app.read_settings()
            profile = make_bundle(system, app.cfg)["profile"]
            if independent.get():
                profile["mapping2"] = {name: var.get() for name, var in variables.items()}
            else:
                profile.pop("mapping2", None)
            # Same transaction as profile import: pause object input,
            # preserve local artwork, roll back on storage failure.
            if app.apply_portable_controls(system, profile):
                window.destroy()
        except (OSError, ValueError, TypeError, tk.TclError):
            status.set("Could not save secondary mappings. Check controls and storage.")

    buttons = ttk.Frame(body)
    buttons.pack(fill="x")
    for label, command in (("Copy primary", reset), ("Apply mappings", apply),
                           ("Cancel", window.destroy)):
        ttk.Button(buttons, text=label, command=command).pack(side="left", padx=3)
    window.bind("<Escape>", lambda _event: window.destroy())
    return window
