"""Optional asynchronous, read-only console compatibility matrix."""
import json
from queue import Empty, Queue
from threading import Event, Thread
import tkinter as tk
from tkinter import ttk

from anything_plays.console_compatibility import inspect_routes, safe_report
from anything_plays.systems import SYSTEMS

POLL_MS = 100
POLL_LIMIT = 300
LABELS = {"located": "Core file located", "missing": "Core not located",
          "check_failed": "Check failed", "pending": "Not checked"}


def show_console_compatibility(app, *, resolver=None):
    existing = getattr(app, "_console_matrix_window", None)
    if existing is not None:
        try:
            if existing.winfo_exists():
                existing.lift()
                return existing
        except tk.TclError:
            pass
    window = tk.Toplevel(app.root)
    app._console_matrix_window = window
    window.title("Console compatibility matrix · Anything Plays")
    window.transient(app.root)
    window.geometry("660x560")
    window.minsize(480, 380)
    shell = ttk.Frame(window, padding=14)
    shell.pack(fill="both", expand=True)
    ttk.Label(shell, text="Console compatibility matrix",
              font=("TkDefaultFont", 16, "bold")).pack(anchor="w")
    ttk.Label(shell, text="Check embedded emulator file discovery for every console. "
              "A located file is not proof of native linkage, working games, or hardware compatibility. "
              "External emulator configurations are not tested.",
              wraplength=600, justify="left").pack(anchor="w", pady=(4, 10))
    status = tk.StringVar(master=window, value="Choose Check all consoles.")
    ttk.Label(shell, textvariable=status, wraplength=600,
              justify="left").pack(anchor="w", pady=(0, 8))
    area = ttk.Frame(shell)
    area.pack(fill="both", expand=True)
    table = ttk.Treeview(area, columns=("console", "discovery"), show="headings",
                         selectmode="browse", height=12)
    table.heading("console", text="Console")
    table.heading("discovery", text="Embedded route")
    table.column("console", width=300, minwidth=220)
    table.column("discovery", width=160, minwidth=120)
    scrollbar = ttk.Scrollbar(area, orient="vertical", command=table.yview)
    table.configure(yscrollcommand=scrollbar.set)
    scrollbar.pack(side="right", fill="y")
    table.pack(side="left", fill="both", expand=True)
    for key, system in SYSTEMS.items():
        table.insert("", "end", iid=key, values=(system.title, LABELS["pending"]))
    footer = ttk.Frame(shell)
    footer.pack(fill="x", pady=(10, 0))
    state = {"closed": False, "poll": None, "token": None, "report": None}

    def cancel():
        token = state["token"]
        if token is not None:
            token.set()
        state["token"] = None
        if state["poll"] is not None:
            try:
                window.after_cancel(state["poll"])
            except tk.TclError:
                pass
        state["poll"] = None

    def retire(event=None):
        if event is not None and event.widget is not window:
            return
        if state["closed"]:
            return
        state["closed"] = True
        cancel()
        if getattr(app, "_console_matrix_window", None) is window:
            app._console_matrix_window = None

    def close():
        retire()
        window.destroy()

    def copy():
        if state["report"] is None:
            return
        try:
            window.clipboard_clear()
            window.clipboard_append(json.dumps(state["report"], indent=2) + "\n")
            status.set("Discovery snapshot copied. No paths, ROM names, or device data.")
        except tk.TclError:
            status.set("Could not copy the discovery snapshot.")

    def finish(message, rows=None):
        state["poll"] = None
        state["token"] = None
        state["report"] = None
        check.configure(state="normal")
        copy_button.configure(state="disabled")
        if rows is not None:
            try:
                report = safe_report(rows)
                for row in rows:
                    table.item(row.system, values=(SYSTEMS[row.system].title, LABELS[row.state]))
                state["report"] = report
                copy_button.configure(state="normal")
                message = (f"{report['located']} of {len(SYSTEMS)} routes located · "
                           f"{report['missing']} missing · {report['check_failed']} checks failed. "
                           "File discovery only.")
            except (ValueError, tk.TclError):
                message = "Could not validate the discovery snapshot."
        status.set(message)

    def start():
        if state["closed"] or state["token"] is not None:
            return
        prior = getattr(app, "_console_matrix_worker_done", None)
        if prior is not None and not prior.is_set():
            status.set("A previous check is still returning. Try again after it finishes.")
            return
        # Do not run expensive native provenance/file checks during gameplay.
        emu = getattr(app, "emu", None)
        if (getattr(emu, "running", False) or getattr(emu, "launching", False)
                or getattr(app, "current_rom", None)):
            status.set("Stop gameplay before checking all embedded console routes.")
            return
        state["report"] = None
        copy_button.configure(state="disabled")
        check.configure(state="disabled")
        for key in SYSTEMS:
            table.item(key, values=(SYSTEMS[key].title, LABELS["pending"]))
        token, done, result = Event(), Event(), Queue(maxsize=1)
        state["token"] = token
        app._console_matrix_worker_done = done
        status.set("Checking local core files…")

        def worker():
            try:
                kwargs = {"cancelled": token}
                if resolver is not None:
                    kwargs["resolver"] = resolver
                rows = inspect_routes(**kwargs)
                if not token.is_set():
                    result.put_nowait(rows)
            except Exception:
                if not token.is_set():
                    result.put_nowait(None)
            finally:
                done.set()

        def poll(attempt=0):
            state["poll"] = None
            if state["closed"] or state["token"] is not token:
                return
            try:
                rows = result.get_nowait()
            except Empty:
                if attempt >= POLL_LIMIT:
                    token.set()
                    finish("Check timed out. A slow filesystem may still be returning; retry later.")
                else:
                    state["poll"] = window.after(POLL_MS, lambda: poll(attempt+1))
                return
            finish("Check did not complete.", rows)

        try:
            Thread(target=worker, daemon=True, name="console-discovery").start()
        except Exception:
            token.set()
            done.set()
            finish("Could not start local discovery.")
            return
        try:
            state["poll"] = window.after(POLL_MS, poll)
        except tk.TclError:
            token.set()
            retire()

    check = ttk.Button(footer, text="Check all consoles", command=start)
    check.pack(side="left")
    copy_button = ttk.Button(footer, text="Copy safe report", command=copy, state="disabled")
    copy_button.pack(side="left", padx=(8,0))
    ttk.Button(footer, text="Close", command=close).pack(side="right")
    window.protocol("WM_DELETE_WINDOW", close)
    window.bind("<Destroy>", retire, add="+")
    window.bind("<Escape>", lambda _: close())
    return window
