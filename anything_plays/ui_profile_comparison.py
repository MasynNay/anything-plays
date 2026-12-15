"""Read-only comparison of current and saved control profiles."""
from pathlib import Path
import tkinter as tk
from tkinter import ttk

from anything_plays.control_playground import ControlPlayground
from anything_plays.named_presets import NamedPresetStore
from anything_plays.profile_comparison import RECIPES, compare_profiles
from anything_plays.ui_control_playground import snapshot_playground
from anything_plays.systems import SYSTEMS


def show_profile_comparison(app, parent):
    existing = getattr(parent, "_profile_comparison", None)
    if existing is not None and existing.winfo_exists():
        existing.lift()
        return existing
    current = snapshot_playground(app)
    system = current.system
    store = NamedPresetStore(
        Path(app.preferences_path).with_name("named-control-presets.json"), app.THEMES
    )
    choices = {"Current editor": None}
    warning = ""
    try:
        choices.update(("Saved: " + name, name) for name in store.list(system))
    except (OSError, ValueError, TypeError):
        warning = "Saved presets unavailable. Current editor comparison remains available."
    win = tk.Toplevel(parent)
    parent._profile_comparison = win
    win.transient(parent)
    win.title("Tracking profile comparison")
    win.geometry("870x570")
    win.minsize(650, 450)
    body = ttk.Frame(win, padding=12)
    body.pack(fill="both", expand=True)
    ttk.Label(body, text="Compare routing · " + SYSTEMS[system].title,
              font=("TkDefaultFont", 15, "bold")).pack(anchor="w")
    ttk.Label(body, text="Both layouts receive identical generated positions. Compare confirmed "
              "camera observations, not physical detection accuracy or game latency. "
              "Nothing is applied or saved.", wraplength=620).pack(anchor="w", pady=(4, 8))
    selection = ttk.Frame(body)
    selection.pack(fill="x")
    a = tk.StringVar(win, value="Current editor")
    b = tk.StringVar(win, value=next((k for k in choices if choices[k] is not None), "Current editor"))
    recipe = tk.StringVar(win, value=RECIPES[0])
    for i, (label, var, values) in enumerate((
        ("Layout A", a, tuple(choices)), ("Layout B", b, tuple(choices)),
        ("Movement recipe", recipe, RECIPES)
    )):
        selection.columnconfigure(i, weight=1)
        ttk.Label(selection, text=label).grid(row=0, column=i, sticky="w", padx=4)
        ttk.Combobox(selection, values=values, textvariable=var, state="readonly",
                     width=18).grid(row=1, column=i, sticky="ew", padx=4)
    status = tk.StringVar(win, value=warning or "Choose profiles and run a comparison.")
    ttk.Label(body, textvariable=status, wraplength=620, justify="left").pack(anchor="w", pady=8)
    holder = ttk.Frame(body)
    holder.pack(fill="both", expand=True)
    cols = ("step", "phase", "positions", "a1", "a2", "b1", "b2", "diff")
    table = ttk.Treeview(holder, columns=cols, show="headings")
    for key, label, width in zip(cols, ("#", "Phase", "Color 1 / 2 positions", "A P1", "A P2",
                                            "B P1", "B P2", "Changed ports"),
                                   (35, 78, 145, 90, 90, 90, 90, 92)):
        table.heading(key, text=label)
        table.column(key, width=width, minwidth=30, anchor="center")
    scroll = ttk.Scrollbar(holder, orient="vertical", command=table.yview)
    horizontal = ttk.Scrollbar(body, orient="horizontal", command=table.xview)
    table.configure(yscrollcommand=scroll.set, xscrollcommand=horizontal.set)
    scroll.pack(side="right", fill="y")
    table.pack(side="left", fill="both", expand=True)
    horizontal.pack(fill="x")
    differences_only = tk.BooleanVar(win, value=False)
    result = None

    def render():
        for row in table.get_children():
            table.delete(row)
        if result is None:
            return
        for index, row in enumerate(result.rows, 1):
            if differences_only.get() and not row.different_ports:
                continue
            positions = " / ".join("–" if p is None else f"{p[0]:.2f},{p[1]:.2f}"
                                   for p in row.positions)
            actions = [", ".join(port) or "–" for observation in (row.left, row.right)
                       for port in observation.confirmed]
            changed = ", ".join(f"P{i+1}" for i in row.different_ports) or "–"
            table.insert("", "end", values=(index, row.phase, positions, *actions, changed))

    def model(label):
        name = choices[label]
        if name is None:
            return current
        bundle = store.get(system, name)
        return ControlPlayground(system, bundle["profile"], embedded=current.embedded)

    def run():
        nonlocal result
        result = None
        render()
        if getattr(app, "_closing", False) or app.system_key.get() != system:
            status.set("Console changed. Close and reopen this comparison.")
            return
        try:
            result = compare_profiles(model(a.get()), model(b.get()), recipe.get())
        except (OSError, ValueError, KeyError, TypeError, tk.TclError):
            status.set("Comparison unavailable. Check the selected presets and reopen if needed.")
            return
        p1, p2 = result.port_differences
        sa, sb = result.suppressions
        status.set(f"{result.different_steps}/{len(result.rows)} observations differ · "
                   f"P1 {p1}, P2 {p2} · suppressed detections A/B: {sa}/{sb}")
        render()

    footer = ttk.Frame(body)
    footer.pack(fill="x", pady=(8, 0))
    ttk.Button(footer, text="Run comparison", command=run).pack(side="left")
    ttk.Checkbutton(footer, text="Differences only", variable=differences_only,
                    command=render).pack(side="left", padx=10)
    ttk.Button(footer, text="Close", command=win.destroy).pack(side="right")
    ttk.Label(body, text="Current editor is captured at opening; reopen after edits.",
              wraplength=620).pack(anchor="w", pady=(4, 0))
    win.bind("<Escape>", lambda _event: win.destroy())
    return win
