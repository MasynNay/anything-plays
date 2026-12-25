"""Explicit, default-cancel review and root-owned completion for offline SRAM."""
import errno
from queue import Empty, Queue
from threading import Thread
import tkinter as tk
from tkinter import messagebox, ttk

from anything_plays.restore_review import run_reserved


def _display(path):
    # Escape control characters in filenames, including bidi controls.
    return repr(str(path))[1:-1]


def confirm_restore(parent, review):
    plan = review.plan
    decision = False
    win = tk.Toplevel(parent)
    win.withdraw()
    win.title("Review save restoration")
    win.transient(parent)
    frame = ttk.Frame(win, padding=16)
    frame.pack(fill="both", expand=True)
    ttk.Label(frame, text="Replace this game's current progress?",
              font=("TkDefaultFont", 13, "bold")).pack(anchor="w")
    ttk.Label(frame, text=f"{plan.system.upper()}  ·  {plan.target.size:,} bytes  ·  "
              f"{'User save folder' if plan.origin == 'user' else 'Beside ROM'}").pack(anchor="w", pady=5)
    details = tk.Text(frame, width=66, height=11, wrap="char", padx=8, pady=6)
    scroll = ttk.Scrollbar(frame, orient="vertical", command=details.yview)
    details.configure(yscrollcommand=scroll.set)
    for label, path in (("Game", plan.rom.path), ("Backup to read", plan.packet.path),
                        ("Save to replace", plan.target.path), ("Rollback copy", review.rollback)):
        details.insert("end", f"{label}\n{_display(path)}\n\n")
    details.insert("end", "Current SHA-256\n" + plan.target.digest +
                   "\n\nIncoming SHA-256\n" + plan.incoming_digest)
    details.configure(state="disabled")
    area = ttk.Frame(frame)
    area.pack(fill="both", expand=True, pady=5)
    scroll.pack(in_=area, side="right", fill="y")
    details.pack(in_=area, fill="both", expand=True)
    ttk.Label(frame, wraplength=475, justify="left", text=(
        "A verified rollback copy will be kept beside the backup. A matching checksum "
        "cannot prove that the backup is trustworthy or contains valid game progress."
    )).pack(anchor="w", pady=(5, 8))
    stopped = tk.BooleanVar(win, False)
    trusted = tk.BooleanVar(win, False)
    def accept():
        nonlocal decision
        if stopped.get() and trusted.get():
            decision = True
            win.destroy()
    def refresh():
        apply.state(["!disabled" if stopped.get() and trusted.get() else "disabled"])
    ttk.Checkbutton(frame, variable=stopped, command=refresh,
                    text="All emulators and save-sync tools are stopped.").pack(anchor="w")
    ttk.Checkbutton(frame, variable=trusted, command=refresh,
                    text="I trust this backup and want to replace the listed save.").pack(anchor="w")
    actions = ttk.Frame(frame)
    actions.pack(fill="x", pady=(12, 0))
    apply = ttk.Button(actions, text="Replace save", command=accept, state="disabled")
    apply.pack(side="right")
    cancel = ttk.Button(actions, text="Cancel", command=win.destroy)
    cancel.pack(side="right", padx=6)
    win.bind("<Escape>", lambda event: win.destroy())
    win.protocol("WM_DELETE_WINDOW", win.destroy)
    win.deiconify()
    win.wait_visibility()
    win.grab_set()
    cancel.focus_set()
    win.wait_window()
    return decision


def _failure_summary(error):
    """Use fixed messages so filesystem exceptions cannot leak private data."""
    if isinstance(error, BlockingIOError):
        return "The save folder is busy. Wait for the other operation to finish and review again."
    if isinstance(error, FileExistsError):
        return "The rollback filename is already in use. Start a new review to get a new filename."
    if isinstance(error, PermissionError):
        return "Access denied. Check whether you can write to the backup and save folders."
    if isinstance(error, OSError) and error.errno == errno.ENOSPC:
        return "Storage is full. Check free space in both folders before trying again."
    if isinstance(error, (ValueError, FileNotFoundError)):
        return "The reviewed files or session changed. Compare the backup and start a new review."
    return "Restore stopped. Verify the save and any rollback copy before playing."


def start_restore(app, review, epoch, report):
    """Take the lease on Tk. Close of a child window cannot release it."""
    gate = app._restore_gate
    lease = gate.acquire(app, epoch)
    if lease is None:
        return False
    results = Queue(maxsize=1)
    def worker():
        result = None
        reason = "Restore interrupted. Verify the save before playing."
        try:
            result = run_reserved(review, lease)
        except Exception as error:
            reason = _failure_summary(error)
        finally:
            results.put((result, reason))

    def finish():
        nonlocal finish
        try:
            result, reason = results.get_nowait()
        except Empty:
            app.root.after(50, finish)
            return
        try:
            verified = result is not None and result.status == "published_verified"
            if result is None:
                summary = reason
            elif verified:
                summary = "Save restored and verified. Keep the rollback copy to undo this change."
            else:
                summary = "Save replaced, but verification was incomplete. Check the rollback copy before playing."
            app.game_status.set(summary)
            report(summary, review if verified else None)
            notify = messagebox.showinfo if verified else messagebox.showwarning
            location = "Planned rollback location" if result is None else "Rollback location"
            notify("Save Recovery Center", summary + "\n\n" + location + "\n" +
                   _display(review.rollback), parent=app.root)
        finally:
            lease.release()
            # Drop the recursive callback and its Tk references on this thread.
            finish = None

    # Schedule on the root before starting the worker. Destroying the
    # originating catalog must never leave the application locked.
    thread = None
    job = None
    try:
        thread = Thread(target=worker, daemon=False, name="save-restore")
        job = app.root.after(50, finish)
        thread.start()
    except Exception:
        if thread is None or thread.ident is None:
            lease.release()
            if job is not None:
                app.root.after_cancel(job)
            finish = None
            return False
    return True
