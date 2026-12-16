"""Read-only comparison of current and saved control profiles."""
from pathlib import Path
import tkinter as tk
from tkinter import ttk

from anything_plays.control_playground import ControlPlayground
from anything_plays.named_presets import NamedPresetStore
from anything_plays.profile_comparison import RECIPES, compare_profiles, compare_probe_pages
from anything_plays.layout_probes import PROBE_RECIPES
from anything_plays.boundary_probes import BOUNDARY_RECIPES

PAGED_RECIPES = (*PROBE_RECIPES, *BOUNDARY_RECIPES)
from anything_plays.movement_recipes import CUSTOM_RECIPE, EXAMPLE, MAX_RECIPE_CHARS, parse_recipe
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
    win.geometry("930x590")
    win.minsize(750, 470)
    body = ttk.Frame(win, padding=12)
    body.pack(fill="both", expand=True)
    ttk.Label(body, text="Compare routing · " + SYSTEMS[system].title,
              font=("TkDefaultFont", 15, "bold")).pack(anchor="w")
    ttk.Label(body, text="Both layouts receive identical generated positions. Compare confirmed "
              "camera observations, not physical detection accuracy or game latency. "
              "Comparisons never apply or save controls. Recipes can be saved explicitly.", wraplength=620).pack(anchor="w", pady=(4, 8))
    selection = ttk.Frame(body)
    selection.pack(fill="x")
    a = tk.StringVar(win, value="Current editor")
    b = tk.StringVar(win, value=next((k for k in choices if choices[k] is not None), "Current editor"))
    recipe = tk.StringVar(win, value=RECIPES[0])
    for i, (label, var, values) in enumerate((
        ("Layout A", a, tuple(choices)), ("Layout B", b, tuple(choices)),
        ("Movement recipe", recipe, (*RECIPES, *PAGED_RECIPES, CUSTOM_RECIPE))
    )):
        selection.columnconfigure(i, weight=1)
        ttk.Label(selection, text=label).grid(row=0, column=i, sticky="w", padx=4)
        ttk.Combobox(selection, values=values, textvariable=var, state="readonly",
                     width=18).grid(row=1, column=i, sticky="ew", padx=4)
    page = tk.StringVar(win, value="1")
    paging = ttk.Frame(body)
    paging.pack(fill="x", pady=(4, 0))
    ttk.Label(paging, text="Layout probe page (1–8)").pack(side="left")
    page_field = ttk.Spinbox(paging, from_=1, to=8, width=5, textvariable=page)
    page_field.pack(side="left", padx=5)
    all_pages_button = ttk.Button(paging, text="All pages report")
    all_pages_button.pack(side="right", padx=4)
    probe_info = tk.StringVar(win)
    ttk.Label(paging, textvariable=probe_info, wraplength=460).pack(side="left", fill="x", expand=True)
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
    custom_text = EXAMPLE

    def retire_report():
        report = getattr(win, "_tracking_report", None)
        if report is not None and report.winfo_exists():
            report.destroy()

    def retire_replay():
        retire_report()
        replay = getattr(win, "_trajectory_replay", None)
        if replay is not None and replay.winfo_exists():
            replay.destroy()

    def render():
        replay_button.configure(state="normal" if result is not None else "disabled")
        page_field.configure(state="normal" if recipe.get() in PAGED_RECIPES else "disabled")
        all_pages_button.configure(state="normal" if recipe.get() in PAGED_RECIPES else "disabled")
        report_button.configure(state="normal" if result is not None else "disabled")
        for row in table.get_children():
            table.delete(row)
        if result is None:
            return
        for index, row in enumerate(result.rows, 1):
            if differences_only.get() and not row.different_ports:
                continue
            positions = " / ".join("–" if p is None else f"{p[0]:.4f},{p[1]:.4f}"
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
        retire_replay()
        result = None
        probe_info.set("")
        render()
        if getattr(app, "_closing", False) or app.system_key.get() != system:
            status.set("Console changed. Close and reopen this comparison.")
            return
        try:
            number = int(page.get()) if recipe.get() in PAGED_RECIPES else 1
            if not 1 <= number <= 8:
                raise ValueError("Invalid probe page.")
            result = compare_profiles(model(a.get()), model(b.get()), recipe.get(),
                                      custom_text=custom_text if recipe.get() == CUSTOM_RECIPE else None,
                                      probe_page=number)
        except (OSError, ValueError, KeyError, TypeError, tk.TclError):
            status.set("Comparison unavailable. Check the probe page or selected presets.")
            return
        p1, p2 = result.port_differences
        sa, sb = result.suppressions
        status.set(f"{result.different_steps}/{len(result.rows)} observations differ · "
                   f"P1 {p1}, P2 {p2} · suppressed detections A/B: {sa}/{sb}")
        if result.probe_plan is not None:
            plan = result.probe_plan
            if plan.pages:
                unit = "crossings" if getattr(plan, "kind", "") == "boundary" else "positions"
                omitted = getattr(plan, "omitted", 0)
                probe_info.set(f"Page {result.probe_page}/{plan.pages} · {len(plan.points)} shared {unit}"
                               + (f" · {omitted} omitted" if omitted else ""))
            else:
                probe_info.set("No sampleable positions for this color; idle only.")
            notes = (*plan.missing, *plan.blocked)
            if notes:
                status.set(status.get() + "\nNo witness or unavailable: " + ", ".join(notes[:8])
                           + (f" · {len(notes)-8} more (see report counts)" if len(notes)>8 else ""))
        render()

    def report_all():
        if (getattr(app, "_closing", False) or app.system_key.get() != system
                or recipe.get() not in PAGED_RECIPES):
            return
        retire_report()
        try:
            from anything_plays.ui_tracking_diagnostic_report import show_tracking_report
            boundary = recipe.get() in BOUNDARY_RECIPES
            family = BOUNDARY_RECIPES if boundary else PROBE_RECIPES
            pages = compare_probe_pages(model(a.get()), model(b.get()), family.index(recipe.get()), boundary=boundary)
            show_tracking_report(win, pages, system)
        except (OSError, ValueError, KeyError, TypeError, tk.TclError):
            status.set("Diagnostic report unavailable. Check the selected presets.")

    all_pages_button.configure(command=report_all)

    def invalidate(*_args):
        nonlocal result
        retire_replay()
        result = None
        render()
        probe_info.set("")
        status.set("Selection changed. Run comparison to see new results.")

    def edit_recipe():
        existing = getattr(win, "_custom_recipe_window", None)
        if existing is not None and existing.winfo_exists():
            existing.lift()
            return
        editor = tk.Toplevel(win)
        win._custom_recipe_window = editor
        editor.transient(win)
        editor.title("Custom movement recipe")
        editor.geometry("650x795")
        editor.minsize(510, 710)
        panel = ttk.Frame(editor, padding=12)
        panel.pack(fill="both", expand=True)
        ttk.Label(panel, text="Each line: color 1 x,y | color 2 x,y | count. "
                  "Use - for an absent target. Coordinates are normalized from 0 to less than 1. "
                  "Repeat up to 64 observations total; no real-time delay.",
                  wraplength=510, justify="left").pack(anchor="w", pady=(0, 6))
        field = tk.Text(panel, height=6, width=45, wrap="none")
        field.pack(fill="both", expand=True)
        field.insert("1.0", custom_text)
        message = tk.StringVar(editor)
        from anything_plays.ui_movement_board import build_movement_board
        build_movement_board(panel, field, message)
        from anything_plays.movement_recipe_store import MovementRecipeStore
        from anything_plays.ui_movement_recipe_library import build_recipe_library
        recipe_store = MovementRecipeStore(Path(app.preferences_path).with_name("movement-recipes.json"))
        build_recipe_library(panel, field, message, recipe_store)
        ttk.Label(panel, textvariable=message, wraplength=510).pack(anchor="w", pady=5)

        def use():
            nonlocal custom_text
            # Check Tk character count before copying an unbounded paste.
            size = int(field.count("1.0", "end-1c", "chars")[0]) if field.compare("1.0", "!=", "end-1c") else 0
            if size > MAX_RECIPE_CHARS:
                message.set("Recipe exceeds its text limit.")
                return
            value = field.get("1.0", "end-1c")
            try:
                parse_recipe(value)
            except ValueError as exc:
                message.set(str(exc))
                return
            custom_text = value
            recipe.set(CUSTOM_RECIPE)
            invalidate()
            editor.destroy()

        controls = ttk.Frame(panel)
        controls.pack(fill="x")
        ttk.Button(controls, text="Use recipe", command=use).pack(side="left")
        ttk.Button(controls, text="Cancel", command=editor.destroy).pack(side="right")
        ttk.Button(controls, text="Clear draft", command=lambda: field.delete("1.0", "end")).pack(side="left", padx=6)
        editor.bind("<Escape>", lambda _event: editor.destroy())
        field.focus_set()

    def selection_changed(*_args):
        page.set("1")
        invalidate()

    for variable in (a, b, recipe):
        variable.trace_add("write", selection_changed)
    page.trace_add("write", invalidate)

    footer = ttk.Frame(body)
    footer.pack(fill="x", pady=(8, 0))
    ttk.Button(footer, text="Run comparison", command=run).pack(side="left")
    ttk.Button(footer, text="Edit custom recipe", command=edit_recipe).pack(side="left", padx=5)
    def replay():
        if result is not None:
            from anything_plays.ui_trajectory_replay import show_trajectory_replay
            show_trajectory_replay(win, result)
    replay_button = ttk.Button(footer, text="Replay", command=replay, state="disabled")
    replay_button.pack(side="left", padx=4)
    def report_current():
        if result is not None:
            from anything_plays.ui_tracking_diagnostic_report import show_tracking_report
            show_tracking_report(win, (result,), system)
    report_button = ttk.Button(footer, text="Report", command=report_current, state="disabled")
    report_button.pack(side="left", padx=4)
    ttk.Checkbutton(footer, text="Differences only", variable=differences_only,
                    command=render).pack(side="left", padx=10)
    ttk.Button(footer, text="Close", command=win.destroy).pack(side="right")
    ttk.Label(body, text="Current editor is captured at opening; reopen after edits.",
              wraplength=620).pack(anchor="w", pady=(4, 0))
    win.bind("<Escape>", lambda _event: win.destroy())
    render()
    return win
