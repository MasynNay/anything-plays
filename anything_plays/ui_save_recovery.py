"""Selected-game cartridge backup, verification and catalog window."""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from anything_plays.save_recovery import inspect_saves, create_backup, verify_backup, EXTENSION
from anything_plays.ui_library import native_worker_alive
from anything_plays.ui_save_recovery_catalog import show_save_catalog


def offline(app):
    """Fail closed if a native or external emulator is active or shutting down."""
    try:
        emu = app.emu
        external = getattr(app, "external_process", None)
        return (not getattr(app, "_closing", False)
                and not getattr(getattr(app, "_restore_gate", None), "active", False)
                and not getattr(emu, "running", False)
                and not getattr(emu, "launching", False)
                and not native_worker_alive(emu)
                and (external is None or external.poll() is not None))
    except Exception:
        return False


def show_save_recovery(app, parent, system, rom, *, current):
    existing = getattr(parent, "_save_recovery", None)
    if existing is not None and existing.winfo_exists():
        existing.destroy()
    win = tk.Toplevel(parent)
    parent._save_recovery = win
    win.transient(parent)
    win.title("Save Recovery Center · cartridge backup")
    win.geometry("650x440")
    win.minsize(490, 350)
    body = ttk.Frame(win, padding=12)
    body.pack(fill="both", expand=True)
    ttk.Label(body, text="Save Recovery Center", font=("TkDefaultFont", 15, "bold")).pack(anchor="w")
    ttk.Label(body, text=rom.name, wraplength=460).pack(anchor="w", pady=4)
    ttk.Label(body, text="Inspect cartridge-save candidates and create a verified local backup. "
              "Stop all emulator sessions and external save-sync writers first. "
              "Browse backups to check restore options. Native flash, "
              "memory cards and save states are not included.", wraplength=460,
              justify="left").pack(anchor="w", pady=5)
    table = ttk.Treeview(body, columns=("origin","status","size"), show="headings",
                         selectmode="browse", height=4)
    for key,title,width in (("origin","Location",145),("status","Status",170),("size","Bytes",100)):
        table.heading(key,text=title)
        table.column(key,width=width,minwidth=60,anchor="w")
    table.pack(fill="both", expand=True)
    status = tk.StringVar(win)
    ttk.Label(body,textvariable=status,wraplength=460,justify="left").pack(anchor="w",pady=8)
    candidates = {}
    def refresh():
        candidates.clear()
        for item in table.get_children():
            table.delete(item)
        if not current():
            status.set("Console or library changed. Close and reopen.")
            return
        try:
            entries = inspect_saves(rom,system)
        except (OSError,ValueError,TypeError):
            status.set("Cartridge inventory unavailable for this game or console.")
            return
        for entry in entries:
            candidates[entry.origin] = entry
            label = "User save folder" if entry.origin == "user" else "Beside ROM"
            table.insert("","end",iid=entry.origin,values=(label,entry.status,entry.size or "–"))
        status.set("File presence does not prove valid progress. Select a candidate to back up."
                   if offline(app) else "Stop the active emulator before creating a backup.")

    def backup():
        ids = table.selection()
        if not current() or not offline(app):
            status.set("Stop all emulator sessions and reopen if the library changed.")
            return
        if not ids or candidates.get(ids[0]) is None or candidates[ids[0]].status != "available":
            status.set("Select an available cartridge save first.")
            return
        origin = ids[0]
        if not messagebox.askyesno("Create offline save backup",
                "Confirm all emulator sessions and external save writers are stopped. "
                "Create a new backup of this selected candidate? No existing save is changed.",
                parent=win):
            return
        path = filedialog.asksaveasfilename(parent=win,defaultextension=EXTENSION,
                    initialfile="cartridge"+EXTENSION,filetypes=(("Cartridge backup","*.apsave"),))
        if not path:
            return
        if not current() or not offline(app):
            status.set("Game or library changed. Backup canceled.")
            return
        try:
            info = create_backup(rom,system,origin,path)
        except FileExistsError:
            status.set("Choose a new filename. Existing files are never replaced.")
        except (OSError,ValueError,TypeError):
            status.set("Backup could not be created and verified. Original save unchanged.")
        else:
            status.set(f"Verified backup created: {info['bytes']} bytes. "
                       "Checksum verified; in-game validity not tested.")

    def verify():
        path = filedialog.askopenfilename(parent=win,filetypes=(("Cartridge backup","*.apsave"),))
        if not path:
            return
        try:
            info = verify_backup(path)
        except (OSError,ValueError,TypeError):
            status.set("Backup could not be verified. Nothing was restored.")
        else:
            status.set(f"Checksum verified · {info['system'].upper()} · {info['bytes']} bytes. "
                       "This does not verify compatibility with the selected ROM or valid game progress.")

    def catalog():
        if not current() or not offline(app):
            status.set("Stop all emulator sessions and reopen if the library changed.")
            return
        show_save_catalog(win,system,rom,ready=lambda:current() and offline(app), app=app)

    controls=ttk.Frame(body)
    controls.pack(fill="x")
    ttk.Button(controls,text="Refresh",command=refresh).pack(side="left")
    ttk.Button(controls,text="Back up selected…",command=backup).pack(side="left",padx=4)
    ttk.Button(controls,text="Verify backup…",command=verify).pack(side="left",padx=4)
    more=ttk.Frame(body)
    more.pack(fill="x",pady=(5,0))
    ttk.Button(more,text="Browse backups…",command=catalog).pack(side="left")
    ttk.Button(more,text="Close",command=win.destroy).pack(side="right")
    win.bind("<Escape>",lambda _event:win.destroy())
    refresh()
    return win
