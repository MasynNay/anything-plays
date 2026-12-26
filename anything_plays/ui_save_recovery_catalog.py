"""Selected-game catalog, asynchronous review and explicitly confirmed restoration."""
from queue import Empty, Queue
from threading import Event, Thread
import tkinter as tk
from tkinter import filedialog, ttk

from anything_plays.save_recovery_catalog import (
    MAX_DIRECTORY_ENTRIES, MAX_CATALOG_PACKETS, scan_backups, preview_backup, check_listed,
)
from anything_plays.restore_review import assess_review, prepare_review, prepare_undo
from anything_plays.ui_restore_review import confirm_restore, start_restore


def show_save_catalog(parent, system, rom, *, ready, app=None):
    existing = getattr(parent, "_backup_catalog", None)
    if existing is not None and existing.winfo_exists():
        existing.lift()
        return existing
    win = tk.Toplevel(parent)
    parent._backup_catalog = win
    win.title("Save Recovery Center · backup catalog")
    win.transient(parent)
    win.geometry("735x640")
    win.minsize(540, 570)
    body = ttk.Frame(win, padding=12)
    body.pack(fill="both", expand=True)
    ttk.Label(body, text="Backup catalog", font=("TkDefaultFont", 15, "bold")).pack(anchor="w")
    ttk.Label(body, text=rom.name, wraplength=470).pack(anchor="w", pady=4)
    ttk.Label(body, text="Choose a folder to list local backup files. Select one packet "
              "to verify its checksum and compare it to this game's ROM and offline saves. "
              "Linux GB/GBC restore supports 8 or 32 KiB MBC1, MBC3 (no clock) and MBC5 battery saves.", wraplength=470,
              justify="left").pack(anchor="w", pady=4)
    table_frame = ttk.Frame(body)
    table_frame.pack(fill="both", expand=True, pady=4)
    table = ttk.Treeview(table_frame, columns=("name", "size", "check"), show="headings",
                         selectmode="browse", height=6)
    table.heading("name",text="Backup packet")
    table.heading("check", text="Last check")
    table.column("check", width=170, minwidth=145, anchor="w")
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
    catalog = None
    cancel_check = Event()
    pending = None
    poll_id = None
    closed = False

    reviewing = False
    review_epoch = None
    review_packet = None
    last_restore = None
    undoing = False

    def controls_enabled(enabled):
        for button in (choose_button, preview_button, readiness_button, restore_button):
            button.state(["!disabled" if enabled else "disabled"])

        check_button.state(["!disabled" if enabled and entries else "disabled"])
        undo_button.state(["!disabled" if enabled and last_restore is not None else "disabled"])

    def report(message, completed=None):
        nonlocal reviewing, last_restore
        if completed is not None:
            last_restore = completed
        reviewing = False
        if not closed:
            controls_enabled(True)
            status.set(message)

    def still_selected():
        if undoing:
            return last_restore is not None and review_packet == last_restore.rollback
        ids = table.selection()
        return bool(ids and entries.get(ids[0]) == review_packet)

    def finish_review(review):
        nonlocal reviewing
        reviewing = True
        controls_enabled(False)
        gate = app._restore_gate
        if not still_selected() or gate.epoch != review_epoch:
            report("Selection or session changed. Review the selected backup again.")
            return
        try:
            confirmed = confirm_restore(win, review)
        except tk.TclError:
            confirmed = False
        if not confirmed or closed:
            report("Restore canceled. No save was changed.")
            return
        if (not allowed() or not still_selected() or gate.epoch != review_epoch
                or app.system_key.get() != system):
            report("Selection or session changed. Restore canceled.")
            return
        if not start_restore(app, review, review_epoch, report):
            report("Unload the game, wait for shutdown or updates, and try again.")
            return
        status.set("Restoring save… Keep the application open until verification finishes.")

    def allowed():
        try:
            return bool(ready())
        except Exception:
            return False

    def finish():
        nonlocal pending, poll_id, catalog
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
        controls_enabled(True)
        if not allowed():
            status.set("Game, library or emulator state changed. Result discarded. "
                       "Stop all emulators and reopen if the library changed.")
            return
        if not success:
            status.set("Could not read or verify the selected backup data. Nothing was restored.")
            return
        if kind == "restore":
            if isinstance(result, str):
                status.set(result)
                return
            finish_review(result)
            return
        if kind == "check":
            for key, value in zip(entries, result.labels):
                table.set(key, "check", value)
            summary = (f"Matching packets {result.matches} · Distinct saves {result.distinct} · "
                       f"{result.failed} failed or changed · {result.skipped} unchecked. "
                       "Packets in the same numbered set contain identical save bytes. "
                       "Compare a packet before restoring.")
            if result.skipped:
                summary += " The 128 MiB check limit was reached."
            if catalog.limited:
                summary += " Partial folder listing."
            status.set(summary)
            return
        if kind == "scan":
            catalog = result
            for index, entry in enumerate(result.entries):
                key = str(index)
                entries[key] = entry.path
                table.insert("","end",iid=key,values=(entry.path.name, entry.size, "Unchecked"))
            controls_enabled(True)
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
        if reviewing or pending is not None or closed or not allowed():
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
        controls_enabled(False)
        status.set("Reading backup data… No files are changed.")
        try:
            Thread(target=run,daemon=True).start()
        except RuntimeError:
            result_queue.put((False,None))
        poll_id = win.after(50,finish)

    def check():
        if not entries or reviewing or pending is not None or closed or not allowed():
            status.set("Choose a folder and stop emulator sessions first.")
            return
        listed = catalog.entries
        for key in entries:
            table.set(key, "check", "Unchecked")
        launch("check", lambda: check_listed(rom, system, listed, canceled=cancel_check.is_set))

    def choose():
        if reviewing or pending is not None or not allowed():
            status.set("Stop all emulator sessions and reopen if the library changed.")
            return
        directory = filedialog.askdirectory(parent=win,mustexist=True)
        if closed or not directory:
            return
        if not allowed():
            status.set("Game or emulator state changed. Folder scan canceled.")
            return
        entries.clear()
        for item in table.get_children():
            table.delete(item)
        launch("scan",lambda:scan_backups(directory))

    def selected_action(kind, action):
        if reviewing or pending is not None or not allowed():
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
        selected_action("readiness", assess_review)

    def restore(*, undo=False):
        nonlocal review_epoch, review_packet, undoing
        if reviewing or pending is not None or not allowed():
            status.set("Unload the game before reviewing a restore.")
            return
        undoing = undo
        review_epoch = app._restore_gate.epoch
        if undo:
            previous = last_restore
            if previous is None:
                return
            review_packet = previous.rollback
            def undo_action():
                try:
                    return prepare_undo(previous)
                except ValueError as error:
                    return str(error)
            launch("restore", undo_action, label=review_packet.name)
            return
        selected = table.selection()
        if not selected or selected[0] not in entries:
            status.set("Select a backup packet first.")
            return
        review_packet = entries[selected[0]]
        def review_action(rom, system, packet):
            try:
                return prepare_review(rom, system, packet)
            except ValueError as error:
                return str(error)
        selected_action("restore", review_action)

    def destroyed(event):
        nonlocal closed, poll_id, pending, status, finish
        if event.widget is win:
            closed = True
            cancel_check.set()
            if poll_id is not None:
                win.after_cancel(poll_id)
                poll_id = None
            pending = None
            # Break the self-scheduling poll cycle while Tk is still on its
            # owner thread. A later worker GC must never finalize StringVar.
            finish = None
            status = None
            if getattr(parent, "_backup_catalog", None) is win:
                parent._backup_catalog = None

    choose_button = ttk.Button(controls,text="Choose folder…",command=choose)
    choose_button.pack(side="left")
    check_button = ttk.Button(controls, text="Check listed backups", command=check, state="disabled")
    check_button.pack(side="left", padx=4)
    preview_button = ttk.Button(controls,text="Compare selected…",command=preview)
    preview_button.pack(side="left",padx=4)

    more = ttk.Frame(body)
    more.pack(fill="x", pady=(5, 0))
    readiness_button = ttk.Button(more, text="Restore readiness…", command=readiness)
    readiness_button.pack(side="left", padx=(0, 4))
    restore_button = ttk.Button(more, text="Review and restore…", command=restore)
    undo_button = ttk.Button(more, text="Review undo…", command=lambda: restore(undo=True),
                             state="disabled")
    if getattr(app, "_restore_gate", None) is not None:
        restore_button.pack(side="left")
        undo_button.pack(side="left", padx=4)
    ttk.Button(more,text="Close",command=win.destroy).pack(side="right")
    win.bind("<Destroy>",destroyed,add="+")
    win.bind("<Escape>",lambda _event:win.destroy())
    return win
