"""Local manual physical acceptance checklist, launched from Check my setup.

The dialog does not inspect devices, start native cores, persist personal
details or automatically upload results. Every observation starts untested.
"""

import json
import tkinter as tk
from tkinter import messagebox, ttk

from anything_plays.hardware_acceptance import (
    CHECKS, PLATFORMS, build_report, empty_results,
)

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

    window = tk.Toplevel(app.root)
    app._hardware_acceptance_window = window
    window.title("Real-device acceptance · Anything Plays")
    window.transient(app.root)
    window.geometry("695x690")
    window.minsize(510, 425)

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
            "Mark only checks you personally performed. Everything begins "
            "as Not tested. This does not run tests, certify a platform, "
            "upload data or replace official release review."
        ),
        wraplength=630, justify="left",
    ).pack(anchor="w", pady=(4, 10))

    host_row = ttk.Frame(shell)
    host_row.pack(fill="x", pady=(0, 9))
    ttk.Label(host_row, text="Computer tested:").pack(side="left")
    platform_var = tk.StringVar(master=window, value=PLATFORMS[-1])
    ttk.Combobox(
        host_row, state="readonly", values=PLATFORMS,
        textvariable=platform_var, width=25,
    ).pack(side="left", padx=(8, 0))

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
    for key, label, guidance in CHECKS:
        group = ttk.LabelFrame(checklist_frame, text=label, padding=9)
        group.pack(fill="x", pady=(0, 7), padx=(0, 5))
        ttk.Label(
            group, text=guidance, wraplength=560, justify="left",
        ).pack(anchor="w", fill="x")
        choice = tk.StringVar(master=window, value=_CHOICES[0][0])
        selections[key] = choice
        ttk.Combobox(
            group, textvariable=choice, state="readonly",
            values=tuple(label for label, _ in _CHOICES),
            width=29,
        ).pack(anchor="w", pady=(6, 0))

    status = tk.StringVar(
        master=window,
        value="No observations collected. Report stays on this computer.",
    )

    def copy_report():
        try:
            results = {key: _LOOKUP[choice.get()]
                       for key, choice in selections.items()}
            report = build_report(platform_var.get(), results)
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

    def reset():
        for key, choice in selections.items():
            choice.set("Not tested")
        status.set("All results reset to Not tested; nothing was uploaded.")

    buttons = ttk.Frame(shell)
    buttons.pack(fill="x", pady=(9, 0))
    ttk.Button(
        buttons, text="Copy safe hardware report",
        command=copy_report, style="Accent.TButton",
    ).pack(side="left")
    ttk.Button(
        buttons, text="Reset all", command=reset,
    ).pack(side="left", padx=(8, 0))
    ttk.Button(
        buttons, text="Close", command=close,
    ).pack(side="right")
    ttk.Label(
        shell, textvariable=status, wraplength=615, justify="left",
    ).pack(anchor="w", pady=(7, 0))
    return window
