"""Local manual physical acceptance checklist, launched from Check my setup.

No devices are probed, no native cores start and nothing is uploaded.
Human-observed progress may be explicitly saved as a bounded local file.
"""

import json
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from anything_plays.hardware_acceptance import (
    CHECKS, PLATFORMS,
)
from anything_plays import field_build
from anything_plays.hardware_acceptance_progress import LocalAcceptanceProgress

_CHOICES = (
    ("Not tested", "not_tested"),
    ("Pass — I observed this", "pass"),
    ("Fail — needs work", "fail"),
    ("Not applicable on this host", "not_applicable"),
)
_LOOKUP = dict(_CHOICES)


def show_hardware_acceptance(app):
    existing = getattr(app, "_hardware_acceptance_window", None)
    if existing is not None:
        try:
            if existing.winfo_exists():
                existing.lift()
                existing.focus_set()
                return existing
        except tk.TclError:
            pass

    try:
        build = field_build.installed_build()
    except (OSError, ValueError, RecursionError):
        messagebox.showerror("Hardware checks", "Cannot verify this test build. Reinstall it before recording observations.", parent=app.root)
        return None
    host = field_build.LABELS[build["target"]] if build else PLATFORMS[-1]
    window = tk.Toplevel(app.root)
    app._hardware_acceptance_window = window
    window.title("Real-device acceptance · Anything Plays")
    window.transient(app.root)
    window.geometry("695x690")
    window.minsize(660 if build else 510, 440)

    def close():
        app._hardware_acceptance_window = None
        try:
            window.destroy()
        except tk.TclError:
            pass

    window.protocol("WM_DELETE_WINDOW", close)
    shell = ttk.Frame(window, padding=(14, 12))
    shell.pack(fill="both", expand=True)
    ttk.Label(
        shell, text="Verify on your own hardware",
        font=("TkDefaultFont", 16, "bold"),
    ).pack(anchor="w")
    ttk.Label(
        shell, text=(
            "Mark only tests you personally performed. A validated local "
            "checklist is restored if you saved one. Untested items stay open."
        ),
        wraplength=630, justify="left",
    ).pack(anchor="w", pady=(4, 10))

    host_row = ttk.Frame(shell)
    host_row.pack(fill="x", pady=(0, 9))
    ttk.Label(host_row, text="Computer tested:").pack(side="left")
    platform_var = tk.StringVar(master=window, value=host)
    ttk.Combobox(
        host_row, state="disabled" if build else "readonly", values=PLATFORMS,
        textvariable=platform_var, width=25,
    ).pack(side="left", padx=(8, 0))

    if build:
        ttk.Label(host_row, text=build["version"]+" · "+build["source_sha"][:10]).pack(side="right")
    holder = ttk.Frame(shell)
    holder.pack(fill="both", expand=True)
    canvas = tk.Canvas(holder, highlightthickness=0, borderwidth=0)
    scrollbar = ttk.Scrollbar(holder, orient="vertical", command=canvas.yview)
    canvas.configure(yscrollcommand=scrollbar.set)
    scrollbar.pack(side="right", fill="y")
    canvas.pack(side="left", fill="both", expand=True)
    checklist_frame = ttk.Frame(canvas)
    embed = canvas.create_window((0, 0), window=checklist_frame, anchor="nw")
    checklist_frame.bind(
        "<Configure>",
        lambda _: canvas.configure(scrollregion=canvas.bbox("all")),
    )
    canvas.bind(
        "<Configure>",
        lambda event: canvas.itemconfigure(embed, width=event.width),
    )

    selections = {}
    groups = {}

    def reveal(key):
        # Canvas contents otherwise disappear offscreen during keyboard navigation.
        canvas.update_idletasks()
        top = groups[key].winfo_y()
        height = max(1, checklist_frame.winfo_height())
        if top < canvas.canvasy(0) or top + groups[key].winfo_height() > canvas.canvasy(canvas.winfo_height()):
            canvas.yview_moveto(top / height)

    for key, label, guidance in CHECKS:
        if build and key == "installation":
            label = "Side-by-side installation"
            guidance = ("Launch the test app with fresh settings. Save a profile and reopen it. "
                        "Check that the stable app and its settings still work separately.")
        group = ttk.LabelFrame(checklist_frame, text=label, padding=9)
        group.pack(fill="x", pady=(0, 7), padx=(0, 5))
        ttk.Label(
            group, text=guidance, wraplength=560, justify="left",
        ).pack(anchor="w", fill="x")
        choice = tk.StringVar(master=window, value=_CHOICES[0][0])
        selections[key] = choice
        groups[key] = group
        picker = ttk.Combobox(
            group, textvariable=choice, state="readonly",
            values=tuple(label for label, _ in _CHOICES),
            width=29,
        )
        picker.pack(anchor="w", pady=(6, 0))
        picker.bind("<FocusIn>", lambda event, key=key: reveal(key))

    counts = tk.StringVar(master=window)

    def refresh(*_):
        values = [var.get() for var in selections.values()]
        counts.set("  ·  ".join(
            f"{values.count(label)} {name}" for (label, _), name in
            zip(_CHOICES, ("untested", "passed", "failed", "N/A"))
        ))

    def next_open():
        for key, choice in selections.items():
            if choice.get() == _CHOICES[0][0]:
                reveal(key)
                groups[key].winfo_children()[-1].focus_set()
                return
        status.set("All checks have an outcome. Review any failures before sharing.")

    for choice in selections.values():
        choice.trace_add("write", refresh)
    refresh()
    summary = ttk.Frame(shell)
    summary.pack(fill="x", pady=(5, 0))
    ttk.Label(summary, textvariable=counts).pack(side="left")
    ttk.Button(summary, text="Next untested", command=next_open).pack(side="right")

    status = tk.StringVar(
        master=window,
        value="No observations collected. No files or reports uploaded.",
    )
    store = None
    preferences_path = getattr(app, "preferences_path", None)
    if preferences_path is not None:
        try:
            store = LocalAcceptanceProgress(
                Path(preferences_path).with_name(field_build.stem(build)+".json" if build else "physical_acceptance_progress.json")
            )
        except (ValueError, TypeError, OSError):
            pass

    def selected_results():
        return {key: _LOOKUP[choice.get()]
                for key, choice in selections.items()}

    def save_progress():
        if store is None:
            status.set("Local progress storage is unavailable in this setup.")
            return
        try:
            store.save(platform_var.get(), selected_results())
        except (ValueError, KeyError, TypeError, OSError):
            status.set("Could not save progress. Your current selections are unchanged.")
            return
        status.set("Progress saved locally. This does not certify any hardware.")

    def load_progress(*, initial=False):
        if store is None:
            if not initial:
                status.set("Local progress storage is unavailable in this setup.")
            return
        try:
            restored = store.load()
        except (ValueError, OSError, TypeError):
            status.set("Saved checklist is invalid or unreadable. Nothing was overwritten.")
            return
        if restored is None:
            if not initial:
                status.set("No saved local checklist found. Selections are unchanged.")
            return
        platform_name, results = restored
        if build and platform_name != host:
            status.set("Saved results are for another platform. Nothing was loaded.")
            return
        labels = {value: label for label, value in _CHOICES}
        for key, choice in selections.items():
            choice.set(labels[results[key]])
        platform_var.set(platform_name)
        status.set("Previously saved local observations restored; not independently verified.")

    def delete_progress():
        if store is None:
            status.set("No local checklist storage is configured.")
            return
        if not messagebox.askyesno(
            "Delete saved checklist?",
            "Delete the stored local checklist? Current on-screen choices will remain.",
            parent=window,
        ):
            return
        try:
            store.delete()
        except OSError:
            status.set("Could not delete saved checklist; local storage may be read-only.")
            return
        status.set("Saved local checklist deleted. Current choices remain on screen.")

    def copy_report():
        try:
            report = field_build.observed(build, platform_var.get(), selected_results())
            payload = json.dumps(report, indent=2) + "\n"
        except (ValueError, KeyError, TypeError):
            status.set("Select a valid result for each check, then copy again.")
            return
        try:
            app.root.clipboard_clear()
            app.root.clipboard_append(payload)
            app.root.update_idletasks()
        except Exception:
            messagebox.showerror(
                "Hardware acceptance",
                "The local report could not be copied.",
                parent=window,
            )
            return
        status.set(
            "Allowlisted manual results copied locally. Share only if you "
            "choose; Not tested never counts as a pass."
        )

    def export_report():
        name = filedialog.asksaveasfilename(parent=window, title="Save a new hardware report",
                    defaultextension=".json", filetypes=[("JSON report","*.json")],
                    initialfile="Hardware-"+build["target"]+"-"+build["source_sha"][:10]+".json")
        if not name:
            return
        try:
            field_build.export_new(name, build, platform_var.get(), selected_results())
        except FileExistsError:
            status.set("Choose a new filename. The existing report was kept.")
        except (OSError, ValueError, KeyError):
            status.set("Could not save the report. Choose a writable folder and a new name.")
        else:
            status.set("Hardware report saved locally. Nothing was uploaded.")

    def reset():
        for key, choice in selections.items():
            choice.set("Not tested")
        status.set("All results reset to Not tested; nothing was uploaded.")

    buttons = ttk.Frame(shell)
    buttons.pack(fill="x", pady=(9, 0))
    ttk.Button(
        buttons, text="Save progress locally",
        command=save_progress,
    ).pack(side="left")
    ttk.Button(
        buttons, text="Load saved progress",
        command=load_progress,
    ).pack(side="left", padx=(8, 0))
    ttk.Button(
        buttons, text="Copy safe hardware report",
        command=copy_report, style="Accent.TButton",
    ).pack(side="right")
    second = ttk.Frame(shell)
    second.pack(fill="x", pady=(7, 0))
    ttk.Button(
        second, text="Reset all", command=reset,
    ).pack(side="left")
    ttk.Button(
        second, text="Delete saved progress", command=delete_progress,
    ).pack(side="left", padx=(8, 0))
    if build:
        ttk.Button(second, text="Export report…", command=export_report).pack(side="left", padx=8)
    ttk.Button(
        second, text="Close", command=close,
    ).pack(side="right")
    ttk.Label(
        shell, textvariable=status, wraplength=615, justify="left",
    ).pack(anchor="w", pady=(7, 0))
    load_progress(initial=True)
    return window
