"""Keyboard-accessible organizer for the current completed ROM scan."""
import tkinter as tk
from tkinter import ttk, messagebox

from anything_plays.rom_favorites import favorite_id
from anything_plays.rom_shelf import matching_roms


def show_rom_favorites(app,store,system,games,*,current,on_change):
    existing=getattr(app,"_rom_favorites_window",None)
    if existing is not None and existing.winfo_exists():
        existing.lift()
        return existing
    try:
        keys=store.load().get(system,set())
    except (OSError,ValueError):
        messagebox.showerror("ROM favorites","Favorites could not be read. Existing data was preserved.",
                             parent=app.root)
        return None
    games=tuple(games)
    win=tk.Toplevel(app.root)
    app._rom_favorites_window=win
    win.title("Organize ROM favorites")
    win.transient(app.root)
    win.geometry("640x480")
    win.minsize(490,360)
    body=ttk.Frame(win,padding=12)
    body.pack(fill="both",expand=True)
    ttk.Label(body,text="Favorites · current console",font=("TkDefaultFont",14,"bold")).pack(anchor="w")
    ttk.Label(body,text="Select a discovered game and mark or unmark it. "
              "No game will launch. Favorites outside the current scan remain saved.",
              wraplength=570).pack(anchor="w",pady=5)
    query=tk.StringVar(win)
    entry=ttk.Entry(body,textvariable=query)
    entry.pack(fill="x",pady=(2,6))
    holder=ttk.Frame(body)
    holder.pack(fill="both",expand=True)
    listing=tk.Listbox(holder,exportselection=False)
    scroll=ttk.Scrollbar(holder,orient="vertical",command=listing.yview)
    listing.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right",fill="y")
    listing.pack(side="left",fill="both",expand=True)
    status=tk.StringVar(win)
    ttk.Label(body,textvariable=status,wraplength=570,justify="left").pack(anchor="w",pady=6)
    shown=[]
    ids={rom:favorite_id(system,rom) for rom in games}
    def refresh(*_):
        shown[:]=matching_roms(games,query.get())
        listing.delete(0,"end")
        for rom in shown:
            # Parent hints distinguish duplicate stems without recording paths.
            listing.insert("end",("★ " if ids[rom] in keys else "    ")+rom.stem+"  ·  "+rom.parent.name)
        visible=sum(key in keys for key in ids.values())
        status.set(f"{visible} favorite(s) in this scan · {len(keys)-visible} outside it. "
                   "Use the buttons below to change the selected game.")
    def change(enabled):
        nonlocal keys
        if not current():
            status.set("Console or library changed. Close and reopen this organizer.")
            return
        selected=listing.curselection()
        if not selected:
            status.set("Select a game first.")
            return
        rom=shown[selected[0]]
        try:
            keys=store.set_favorite(system,rom,enabled)
        except (OSError,ValueError):
            status.set("Could not update favorites. Existing data was preserved.")
            return
        refresh()
        if selected[0]<len(shown):
            listing.selection_set(selected[0])
            listing.see(selected[0])
        on_change(keys)
    def clear():
        nonlocal keys
        if not current():
            status.set("Console or library changed. Close and reopen this organizer.")
            return
        if not messagebox.askyesno("Clear console favorites",
                "Remove all favorites for this console, including those outside this scan? No ROMs are deleted.",
                parent=win) or not current():
            return
        try:
            keys=store.clear_console(system)
        except (OSError,ValueError):
            status.set("Could not clear favorites. Existing data was preserved.")
            return
        refresh()
        on_change(keys)
    def health():
        if not current():
            status.set("Console or library changed. Close and reopen this organizer.")
            return
        from anything_plays.ui_rom_collection_health import show_collection_health
        existing = getattr(win, "_collection_health_window", None)
        if existing is not None and existing.winfo_exists():
            existing.lift()
            return
        win._collection_health_window = show_collection_health(win, games, ids, keys)

    def recovery():
        if not current():
            status.set("Console or library changed. Close and reopen this organizer.")
            return
        selected=listing.curselection()
        if not selected:
            status.set("Select a game to inspect its cartridge saves.")
            return
        from anything_plays.ui_save_recovery import show_save_recovery
        show_save_recovery(app, win, system, shown[selected[0]], current=current)

    tools=ttk.Frame(body)
    tools.pack(fill="x", pady=(0, 6))
    ttk.Button(tools, text="Collection health…", command=health).pack(side="left")
    ttk.Button(tools, text="Save Recovery Center…", command=recovery).pack(side="left", padx=4)
    history = getattr(app, "_recent_rom_history", None)
    if history is not None:
        recent_row = ttk.Frame(body)
        recent_row.pack(fill="x", pady=(0, 6))
        enabled = tk.BooleanVar(win, value=history.enabled)

        def update_history():
            if not current():
                enabled.set(history.enabled)
                status.set("Console or library changed. Close and reopen this organizer.")
                return
            history.set_enabled(enabled.get())
            on_change(keys)

        def clear_history():
            if not current():
                status.set("Console or library changed. Close and reopen this organizer.")
                return
            history.clear()
            on_change(keys)
            status.set("Recent history cleared for every console in this app session.")

        ttk.Checkbutton(recent_row, text="Remember recent games this session",
                        variable=enabled, command=update_history).pack(side="left")
        ttk.Button(recent_row, text="Clear recent", command=clear_history).pack(side="right")
        ttk.Label(body, text="Off by default; no history saved to disk. Use Recently played sorting.",
                  wraplength=570).pack(anchor="w", pady=(0, 6))
    buttons=ttk.Frame(body)
    buttons.pack(fill="x")
    ttk.Button(buttons,text="Add favorite",command=lambda:change(True)).pack(side="left",padx=(0,4))
    ttk.Button(buttons,text="Remove favorite",command=lambda:change(False)).pack(side="left",padx=(0,4))
    ttk.Button(buttons,text="Clear console",command=clear).pack(side="left")
    ttk.Button(buttons,text="Close",command=win.destroy).pack(side="right")
    query.trace_add("write",refresh)
    win.bind("<Escape>",lambda _e:win.destroy())
    refresh()
    on_change(keys)
    entry.focus_set()
    return win
