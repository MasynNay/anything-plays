"""Explicit, default-cancel review and root-owned completion for offline SRAM."""
from queue import Empty, Queue
from threading import Thread
import tkinter as tk
from tkinter import messagebox, ttk

from anything_plays.restore_review import commit_review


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


def start_restore(app, review, epoch, report):
    """Take the lease on Tk. Close of a child window cannot release it."""
    gate = app._restore_gate
    lease = gate.acquire(app, epoch)
    if lease is None:
        return False
    results = Queue(maxsize=1)
    def worker():
        try:
            result = commit_review(review, lease)
        except Exception:
            result = None
        finally:
            lease.release()
        results.put(result)

    def finish():
        try:
            result = results.get_nowait()
        except Empty:
            app.root.after(50, finish)
            return
        if result is None:
            summary = "Restore stopped. Verify the save and any rollback copy before playing."
        elif result.status == "published_verified":
            summary = "Save restored and verified. Use the rollback copy to undo this change."
        else:
            summary = "Save replaced, but verification was incomplete. Check the rollback copy before playing."
        app.game_status.set(summary)
        report(summary)
        notify = messagebox.showinfo if result and result.status == "published_verified" else messagebox.showwarning
        notify("Save Recovery Center", summary + "\n\nRollback location\n" +
               _display(review.rollback), parent=app.root)

    try:
        thread = Thread(target=worker, daemon=False, name="save-restore")
        thread.start()
    except Exception:
        if "thread" not in locals() or thread.ident is None:
            lease.release()
            return False
    app.root.after(50, finish)
    return True
