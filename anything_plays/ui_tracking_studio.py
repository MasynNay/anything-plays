"""A single entry point to existing tracking tools, with explicit snapshot scope."""
import tkinter as tk
from tkinter import ttk

from anything_plays.systems import SYSTEMS
from anything_plays.ui_control_playground import snapshot_playground


TOOLS = (
    ("calibration", "Guided calibration", "Sample a color and measure stability with the existing guided workflow."),
    ("live", "Live inspector", "Observe current detections, suppression and routing without starting a camera."),
    ("playground", "Control playground", "Move synthetic targets through a snapshot of your current layout."),
    ("layout", "Layout inspector", "Inspect zone overlap, reachable actions and geometric coverage."),
    ("scenario", "Scenario lab", "Compare confirmation and overlap settings on generated movement."),
    ("comparison", "Profile comparison", "Compare saved or current layouts on identical motion recipes."),
    ("recommendations", "Configuration review", "Review geometric findings and confirmation trade-offs."),
)


def studio_summary(app):
    """Read current settings, never save or start hardware."""
    system = app.system_key.get()
    model = snapshot_playground(app)
    return (f"{SYSTEMS[system].title} · "
            f"{'Secondary object enabled' if model.secondary_enabled else 'Primary object only'} · "
            f"{model.frames} confirmation observation(s) · "
            f"{'Controls armed' if app.armed else 'Controls paused'}")


def launch_tool(app, parent, key):
    """Each synthetic tool takes a fresh snapshot unless already open."""
    if getattr(app, "_closing", False):
        return None
    if key == "calibration":
        return app.open_calibration_wizard()
    if key == "live":
        from anything_plays.ui_live_tracking_inspector import show_live_tracking_inspector
        return show_live_tracking_inspector(app)
    if key == "playground":
        from anything_plays.ui_control_playground import show_control_playground
        return show_control_playground(app)
    if key == "layout":
        from anything_plays.ui_layout_audit import show_layout_audit
        return show_layout_audit(parent, snapshot_playground(app))
    if key == "scenario":
        from anything_plays.ui_scenario_lab import show_scenario_lab
        return show_scenario_lab(parent, snapshot_playground(app))
    if key == "comparison":
        from anything_plays.ui_profile_comparison import show_profile_comparison
        return show_profile_comparison(app, parent)
    if key == "recommendations":
        from anything_plays.ui_tracking_recommendations import show_tracking_recommendations
        return show_tracking_recommendations(parent, snapshot_playground(app))
    raise ValueError("Unknown tracking tool.")


def show_tracking_studio(app):
    existing = getattr(app, "_tracking_studio_window", None)
    if existing is not None:
        try:
            if existing.winfo_exists():
                existing.lift()
                existing.focus_set()
                return existing
        except tk.TclError:
            pass
    win = tk.Toplevel(app.root)
    app._tracking_studio_window = win
    win.transient(app.root)
    win.title("Tracking Studio")
    win.geometry("660x710")
    win.minsize(485, 620)
    body = ttk.Frame(win, padding=14)
    body.pack(fill="both", expand=True)
    ttk.Label(body, text="Tracking Studio", font=("TkDefaultFont", 17, "bold")).pack(anchor="w")
    ttk.Label(body, text="Calibrate, understand and test your object controls in one place. "
              "Opening this workspace does not arm controls or start a camera.",
              wraplength=450, justify="left").pack(anchor="w", pady=(4, 10))
    summary = tk.StringVar(win)
    status = tk.StringVar(win)
    header = ttk.Frame(body)
    header.pack(fill="x")
    ttk.Label(header, textvariable=summary, wraplength=350,
              justify="left").pack(side="left", fill="x", expand=True)
    def refresh():
        try:
            summary.set(studio_summary(app))
            status.set("Status refreshed. Open synthetic tools again for a new layout snapshot.")
        except Exception:
            summary.set("Current control settings unavailable.")
            status.set("Check current settings, then refresh. No changes were applied.")

    ttk.Button(header, text="Refresh status", command=refresh).pack(side="right")
    def open_tool(key):
        try:
            launch_tool(app, win, key)
            status.set("Tool requested. Synthetic windows use their opening snapshot; "
                       "close and reopen after editing controls.")
        except Exception:
            status.set("Could not open this tool. Check current settings and try again.")
    for key, title, explanation in TOOLS:
        row = ttk.Frame(body, padding=(0, 5))
        row.pack(fill="x")
        labels = ttk.Frame(row)
        labels.pack(side="left", fill="x", expand=True)
        ttk.Label(labels, text=title, font=("TkDefaultFont", 10, "bold")).pack(anchor="w")
        ttk.Label(labels, text=explanation, wraplength=370,
                  justify="left").pack(anchor="w")
        ttk.Button(row, text="Open", command=lambda key=key: open_tool(key)).pack(side="right", padx=(8, 0))
    ttk.Label(body, textvariable=status, wraplength=450,
              justify="left").pack(anchor="w", pady=(8, 4))
    def close():
        app._tracking_studio_window = None
        win.destroy()
    ttk.Button(body, text="Close", command=close).pack(anchor="e")
    win.protocol("WM_DELETE_WINDOW", close)
    win.bind("<Escape>", lambda _event: close())
    refresh()
    return win
