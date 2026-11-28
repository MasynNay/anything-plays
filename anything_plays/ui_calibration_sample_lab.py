"""Frozen camera sample lab within the existing paused calibration transaction."""
import tkinter as tk
from tkinter import ttk, messagebox

from anything_plays.calibration_sample_lab import (
    evaluate_sample, suggest_sample, MAX_SAMPLE_PIXELS,
)


def show_calibration_sample_lab(app):
    parent = getattr(app,"_calibration_window",None)
    if parent is None or getattr(app,"_closing",False):
        return
    existing = getattr(parent,"_sample_lab",None)
    if existing is not None and existing.winfo_exists():
        existing.lift()
        return existing
    if app.cap is None or app.frame is None:
        messagebox.showinfo("Sample tuning lab","Start the camera first.",parent=parent)
        return
    if not getattr(app,"_calibration_sampled",False):
        messagebox.showinfo("Sample tuning lab","Sample the primary target color first.",parent=parent)
        return
    frame = app.frame
    if (getattr(frame,"ndim",0)!=3 or frame.shape[2]!=3 or not frame.size
            or str(frame.dtype)!="uint8" or frame.shape[0]*frame.shape[1]>MAX_SAMPLE_PIXELS):
        messagebox.showinfo("Sample tuning lab","Use a valid sample at 1080p or lower.",
                            parent=parent)
        return
    try:
        from PIL import Image, ImageTk
        snapshot = frame.copy()
        rgb = list(app.cfg["rgb"])
        tol, area = int(app.tolerance.get()), int(app.min_area.get())
        limit = 16 if app.multi_fish_enabled.get() else 1
        system = app.system_key.get()
        capture = app.cap
        image = Image.fromarray(snapshot[:,:,::-1])
        image.thumbnail((520,270))
    except (ValueError, TypeError, OSError, tk.TclError):
        messagebox.showinfo("Sample tuning lab","Check the camera and detection values.",
                            parent=parent)
        return
    window = tk.Toplevel(parent)
    parent._sample_lab = window
    window.title("Camera sample tuning lab")
    window.transient(parent)
    window.minsize(570,540)
    body = ttk.Frame(window,padding=12)
    body.pack(fill="both",expand=True)
    ttk.Label(body,text="Mark the target on this frozen camera sample").pack(anchor="w")
    ttk.Label(body,text="Compare nearby tolerance and minimum-area settings. "
              "A hit means the marked point lies inside a detected contour; "
              "this is not verified object identity.",wraplength=535).pack(anchor="w",pady=4)
    photo = ImageTk.PhotoImage(image,master=window)
    canvas = tk.Canvas(body,width=image.width,height=image.height,highlightthickness=0)
    canvas.pack(pady=4)
    canvas.create_image(0,0,image=photo,anchor="nw")
    canvas._sample_photo = photo
    point = None
    results = {}
    status = tk.StringVar(window,"Click the object you want to track, then analyze.")
    ttk.Label(body,textvariable=status,wraplength=535).pack(anchor="w",pady=5)
    table = ttk.Treeview(body,columns=("tol","area","hit","other","visible"),
                         show="headings",height=6,selectmode="browse")
    for key,label,width in (("tol","Tolerance",75),("area","Min area",85),
                            ("hit","Marked target",105),("other","Other matches*",105),
                            ("visible","Live matches",95)):
        table.heading(key,text=label)
        table.column(key,width=width,anchor="center")
    table.pack(fill="both",expand=True)
    ttk.Label(body,text="*Other matches are observed components, capped at 16, not verified false positives.",
              wraplength=535).pack(anchor="w",pady=3)

    def ready():
        try:
            return (getattr(app,"_calibration_window",None) is parent
                    and not getattr(app,"_closing",False)
                    and app.system_key.get()==system and app.cap is capture
                    and list(app.cfg["rgb"])==rgb
                    and int(app.tolerance.get())==tol and int(app.min_area.get())==area
                    and (16 if app.multi_fish_enabled.get() else 1)==limit)
        except (ValueError,TypeError,tk.TclError):
            return False

    def clear():
        results.clear()
        for row in table.get_children():
            table.delete(row)

    def mark(event):
        nonlocal point
        if not (0<=event.x<image.width and 0<=event.y<image.height):
            return
        point = (event.x*snapshot.shape[1]/image.width,
                 event.y*snapshot.shape[0]/image.height)
        canvas.delete("mark")
        canvas.create_oval(event.x-5,event.y-5,event.x+5,event.y+5,
                           outline="#ffdc62",width=2,tags="mark")
        clear()
        status.set("Marked point selected. Analyze to compare settings.")

    def analyze():
        if not ready():
            status.set("Camera or tuning changed. Close and reopen to sample again.")
            return
        if point is None:
            status.set("Mark the target first.")
            return
        clear()
        try:
            rows = evaluate_sample(snapshot,rgb,point,tol,area,limit)
            best = suggest_sample(rows,tol,area)
            for row in rows:
                iid = table.insert("","end",values=(row.tolerance,row.min_area,
                    "Yes" if row.target_hit else "No",row.other_matches,row.visible_matches))
                results[iid]=row
                if row==best:
                    table.selection_set(iid)
                    table.see(iid)
            if best is None:
                status.set("No candidate contained the marked point. Resample the target color.")
            else:
                status.set(f"Suggested for this sample: tolerance {best.tolerance}, "
                           f"area {best.min_area}. Review before staging.")
        except Exception:
            clear()
            status.set("Sample analysis failed. Check camera and detection values.")

    def stage():
        if not ready():
            status.set("Camera or tuning changed. Close and reopen to sample again.")
            return
        selected = table.selection()
        row = results.get(selected[0]) if selected else None
        if row is None or not row.target_hit:
            status.set("Select a candidate that contains the marked target.")
            return
        if not messagebox.askyesno("Stage calibration settings?",
            f"Use tolerance {row.tolerance} and minimum area {row.min_area} "
            "in the current calibration? Review live tracking before saving.",
            parent=window):
            return
        if not ready():
            return
        app.stop_controls()
        app.tolerance.set(row.tolerance)
        app.min_area.set(row.min_area)
        app._calibration_history.clear()
        app._calibration_reset_stability("Settings changed; repeat stationary check if needed.")
        app._calibration_diagnostics.set("Sample settings staged. Verify live tracking before saving.")
        window.destroy()

    actions = ttk.Frame(body)
    actions.pack(fill="x",pady=5)
    for label,command in (("Analyze sample",analyze),("Stage selected",stage),("Close",window.destroy)):
        ttk.Button(actions,text=label,command=command).pack(side="left",padx=3)
    canvas.bind("<Button-1>",mark)
    window.bind("<Escape>",lambda _event:window.destroy())
    return window
