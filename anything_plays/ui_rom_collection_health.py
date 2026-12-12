"""Local, read-only report for a snapshot of the completed ROM scan."""
import tkinter as tk
from tkinter import ttk

from anything_plays.rom_collection_health import inspect_collection


def show_collection_health(parent, games, ids, favorites):
    report = inspect_collection(games, ids, favorites)
    win = tk.Toplevel(parent)
    win.title("ROM collection health")
    win.transient(parent)
    win.geometry("620x490")
    win.minsize(420, 330)
    body = ttk.Frame(win, padding=12)
    body.pack(fill="both", expand=True)
    ttk.Label(body, text="Collection health · scan snapshot",
              font=("TkDefaultFont", 14, "bold")).pack(anchor="w")
    summary = (
        f"{report.total} discovered games · {report.favorite_count} favorites here\n"
        f"{report.favorites_outside_scan} saved favorites outside this scan\n"
        f"{len(report.similar_titles)} similar-title groups "
        f"({report.similar_game_count} games)"
    )
    ttk.Label(body, text=summary, justify="left").pack(anchor="w", pady=(8, 4))
    extensions = " · ".join(f"{ext}: {count}" for ext, count in report.extensions)
    ttk.Label(body, text=extensions or "No discovered games",
              wraplength=390).pack(anchor="w")
    notes = ("This is a snapshot, not a disk check. Favorites outside it may be "
             "in another folder or beyond the scan limits. Similar titles do "
             "not prove duplicate game contents. Nothing is changed or deleted.")
    if report.at_game_limit:
        notes += " Game scan limit reached; results may be incomplete."
    ttk.Label(body, text=notes, justify="left",
              wraplength=390).pack(anchor="w", pady=8)
    holder = ttk.Frame(body)
    holder.pack(fill="both", expand=True)
    tree = ttk.Treeview(holder, columns=("folder",), show="tree headings",
                        selectmode="browse")
    tree.heading("#0", text="Similar title / game filename")
    tree.heading("folder", text="Local folder")
    tree.column("#0", width=290, minwidth=100)
    tree.column("folder", width=135, minwidth=65)
    scroll = ttk.Scrollbar(holder, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right", fill="y")
    tree.pack(side="left", fill="both", expand=True)
    for group in report.similar_titles:
        node = tree.insert("", "end", text=f"{group.games[0].stem} ({len(group.games)})")
        for game in group.games:
            tree.insert(node, "end", text=game.name, values=(game.parent.name,))
    if not report.similar_titles:
        ttk.Label(body, text="No matching normalized titles in this snapshot.").pack(anchor="w")
    ttk.Button(body, text="Close", command=win.destroy).pack(anchor="e", pady=(8, 0))
    win.bind("<Escape>", lambda _event: win.destroy())
    tree.focus_set()
    return win
