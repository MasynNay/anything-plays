"""Read-only catalog window with one off-main-thread operation at a time."""
from queue import Empty, Queue
from threading import Thread
import tkinter as tk
from tkinter import filedialog, ttk

from anything_plays.save_recovery_catalog import (
    MAX_DIRECTORY_ENTRIES, MAX_CATALOG_PACKETS, scan_backups, preview_backup,
)
from anything_plays.save_restore import assess_restore


def show_save_catalog(parent, system, rom, *, ready):
    existing = getattr(parent, "_backup_catalog", None)
    if existing is not None and existing.winfo_exists():
        existing.lift()
        return existing
    win = tk.Toplevel(parent)
    parent._backup_catalog = win
    win.title("Save Recovery Center · backup catalog")
    win.transient(parent)
    win.geometry("690x560")
    win.minsize(520, 520)
    body = ttk.Frame(win, padding=12)
    body.pack(fill="both", expand=True)
    ttk.Label(body, text="Backup catalog", font=("TkDefaultFont", 15, "bold")).pack(anchor="w")
    ttk.Label(body, text=rom.name, wraplength=470).pack(anchor="w", pady=4)
    ttk.Label(body, text="Choose a folder to list local backup files. Select one packet "
              "to verify its checksum and compare it to this game's ROM and offline saves. "
              "Review restore readiness without changing any save. No restore or deletion is available yet.", wraplength=470,
              justify="left").pack(anchor="w", pady=4)
    table_frame = ttk.Frame(body)
    table_frame.pack(fill="both", expand=True, pady=4)
    table = ttk.Treeview(table_frame, columns=("name", "size"), show="headings",
                         selectmode="browse", height=6)
    table.heading("name",text="Packet (not yet verified)")
    table.column("name",width=340,minwidth=120,anchor="w")
    table.heading("size",text="File bytes")
    table.column("size",width=100,minwidth=80,anchor="e")
    scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=table.yview)
    table.configure(yscrollcommand=scrollbar.set)
    scrollbar.pack(side="right",fill="y")
    table.pack(side="left",fill="both",expand=True)
    status = tk.StringVar(win, value="Choose a folder to begin. Stop emulator sessions "
                                    "and external save writers before comparison.")
    ttk.Label(body,textvariable=status,wraplength=470,justify="left").pack(anchor="w",pady=6)
    controls = ttk.Frame(body)
    controls.pack(fill="x")
    entries = {}
    pending = None
    poll_id = None
    closed = False

    def allowed():
        try:
            return bool(ready())
        except Exception:
            return False

    def finish():
        nonlocal pending, poll_id
        poll_id = None
        if closed or pending is None:
            return
        kind, label, result_queue = pending
        try:
            success, result = result_queue.get_nowait()
        except Empty:
            poll_id = win.after(50,finish)
            return
        pending = None
        choose_button.state(["!disabled"])
        preview_button.state(["!disabled"])
        readiness_button.state(["!disabled"])
        if not allowed():
            status.set("Game, library or emulator state changed. Result discarded. "
                       "Stop all emulators and reopen if the library changed.")
            return
        if not success:
            status.set("Could not read or verify the selected backup data. Nothing was restored.")
            return
        if kind == "scan":
            for index, entry in enumerate(result.entries):
                key = str(index)
                entries[key] = entry.path
                table.insert("","end",iid=key,values=(entry.path.name, entry.size))
            summary = (f"{len(result.entries)} unverified packet(s); "
                       f"{result.rejected} rejected by file type/size checks.")
            if result.limited:
                summary += (f" Scan limited to {MAX_DIRECTORY_ENTRIES} folder entries "
                            f"and {MAX_CATALOG_PACKETS} packets. Results are a partial list.")
            status.set(summary + " Select a packet to inspect.")
        elif kind == "readiness":
            status.set(f"Packet: {label}\nRestore readiness: {result.status.upper()}.\n"
                       f"{result.detail}\nRead-only assessment; no restore performed. "
                       "Game-progress validity is not established.")
        else:
            lines = [f"Packet: {label}", f"Checksum verified · {result.system.upper()} · {result.scope} · "
                     f"{result.size} save bytes.", f"Identity: {result.identity}."]
            for comparison in result.comparisons:
                location = ("User save folder" if comparison.origin == "user" else "Beside ROM")
                lines.append(f"{location}: {comparison.status} ({comparison.size} bytes).")
            if len(result.comparisons) == 2:
                lines.append("An existing user save normally takes precedence when a core loads.")
            lines.append("No game-progress validation or authentication. No restore performed.")
            status.set("\n".join(lines))

    def launch(kind, action, *, label=""):
        nonlocal pending, poll_id
        if pending is not None or closed or not allowed():
            status.set("Stop all emulator sessions and reopen if the library changed.")
            return
        result_queue = Queue(maxsize=1)
        def run():
            # Worker never calls Tk or mutates application state.
            try:
                result_queue.put((True, action()))
            except Exception:
                result_queue.put((False, None))
        pending=(kind,label,result_queue)
        choose_button.state(["disabled"])
        preview_button.state(["disabled"])
        readiness_button.state(["disabled"])
        status.set("Reading backup data… No files are changed.")
        try:
            Thread(target=run,daemon=True).start()
        except RuntimeError:
            result_queue.put((False,None))
        poll_id = win.after(50,finish)

    def choose():
        if pending is not None or not allowed():
            status.set("Stop all emulator sessions and reopen if the library changed.")
            return
        directory = filedialog.askdirectory(parent=win,mustexist=True)
        if not directory:
            return
        if not allowed():
            status.set("Game or emulator state changed. Folder scan canceled.")
            return
        entries.clear()
        for item in table.get_children():
            table.delete(item)
        launch("scan",lambda:scan_backups(directory))

    def selected_action(kind, action):
        if pending is not None or not allowed():
            status.set("Stop all emulator sessions and reopen if the library changed.")
            return
        selected = table.selection()
        if not selected or selected[0] not in entries:
            status.set("Select a backup packet first.")
            return
        packet = entries[selected[0]]
        launch(kind,lambda:action(rom,system,packet),label=packet.name)

    def preview():
        selected_action("preview",preview_backup)

    def readiness():
        selected_action("readiness",assess_restore)

    def destroyed(event):
        nonlocal closed, poll_id, pending
        if event.widget is win:
            closed = True
            if poll_id is not None:
                win.after_cancel(poll_id)
                poll_id = None
            pending = None

    choose_button = ttk.Button(controls,text="Choose folder…",command=choose)
    choose_button.pack(side="left")
    preview_button = ttk.Button(controls,text="Compare selected…",command=preview)
    preview_button.pack(side="left",padx=4)
    readiness_button = ttk.Button(controls,text="Restore readiness…",command=readiness)
    readiness_button.pack(side="left",padx=4)
    ttk.Button(controls,text="Close",command=win.destroy).pack(side="right")
    win.bind("<Destroy>",destroyed,add="+")
    win.bind("<Escape>",lambda _event:win.destroy())
    return win
