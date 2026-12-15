"""Explicit save/load/remove controls for the local recipe library."""
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

from anything_plays.movement_recipe_store import validate_name
from anything_plays.movement_recipes import MAX_RECIPE_CHARS


def build_recipe_library(parent, field, message, store):
    panel = ttk.LabelFrame(parent, text="Saved movement recipes (local)", padding=6)
    panel.pack(fill="x", pady=(0, 6))
    selected = tk.StringVar(panel)
    combo = ttk.Combobox(panel, state="readonly", textvariable=selected)
    combo.pack(fill="x")
    actions = ttk.Frame(panel)
    actions.pack(fill="x", pady=(4, 0))

    def refresh(preferred=None):
        try:
            names = store.list()
        except (OSError, ValueError, TypeError):
            combo.configure(values=())
            selected.set("")
            message.set("Saved recipe library unavailable. Existing file was not modified.")
            return False
        combo.configure(values=names)
        selected.set(preferred if preferred in names else
                     selected.get() if selected.get() in names else
                     names[0] if names else "")
        return True

    def load():
        name = selected.get()
        if not name:
            message.set("Select a saved recipe first.")
            return
        try:
            text = store.get(name)
        except (OSError, ValueError, TypeError):
            message.set("Could not load saved recipe. Draft unchanged.")
            return
        if field.compare("1.0", "!=", "end-1c") and not messagebox.askyesno(
                "Load recipe", "Replace the current draft with the saved recipe?",
                parent=parent):
            return
        field.delete("1.0", "end")
        field.insert("1.0", text)
        message.set("Recipe loaded into draft. Use recipe to replay it.")

    def save():
        size = field.count("1.0", "end-1c", "chars")
        if size and size[0] > MAX_RECIPE_CHARS:
            message.set("Recipe exceeds its text limit.")
            return
        text = field.get("1.0", "end-1c")
        name = simpledialog.askstring("Save movement recipe", "Recipe name:",
                                      parent=parent)
        if name is None:
            return
        try:
            name = validate_name(name)
            existing = next((n for n in store.list() if n.casefold() == name.casefold()), None)
            if existing is not None and not messagebox.askyesno(
                    "Replace saved recipe", "Replace the existing saved recipe?",
                    parent=parent):
                return
            store.save(name, text, replace=existing is not None)
        except (OSError, ValueError, TypeError):
            message.set("Could not save recipe. Check its name, observations and storage.")
            return
        if refresh(name):
            message.set("Recipe saved locally. Active controls remain unchanged.")

    def remove():
        name = selected.get()
        if not name:
            message.set("Select a saved recipe first.")
            return
        if not messagebox.askyesno("Remove saved recipe",
                                  "Remove this saved recipe? The draft will remain unchanged.",
                                  parent=parent):
            return
        try:
            store.delete(name)
        except (OSError, ValueError, TypeError):
            message.set("Could not remove saved recipe. No draft changes made.")
            return
        if refresh():
            message.set("Saved recipe removed. Draft unchanged.")

    for label, command in (("Load", load), ("Save as…", save), ("Remove", remove),
                           ("Refresh", refresh)):
        ttk.Button(actions, text=label, command=command).pack(side="left", padx=(0, 4))
    refresh()
    return panel
