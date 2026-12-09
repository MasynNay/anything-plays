"""Side-by-side grid proposal without committing or replacing any settings."""
import tkinter as tk
from tkinter import ttk

from anything_plays.layout_repair import propose_grid_repair, routing_signature


def show_layout_repair(parent,model,color,*,app=None):
    proposal=propose_grid_repair(model,color)
    baseline=routing_signature(model)
    win=tk.Toplevel(parent)
    win.title("Guided layout repair preview")
    win.transient(parent)
    win.geometry("820x540")
    win.minsize(560,430)
    body=ttk.Frame(win,padding=12)
    body.pack(fill="both",expand=True)
    ttk.Label(body,text="Compare your current layout with a conflict-free grid",
              font=("TkDefaultFont",13,"bold"),wraplength=750).pack(anchor="w")
    ttk.Label(body,text="Review before applying. The proposed grid repositions enabled zones, preserves "
              "mappings and hidden zones, and may change how far an object must move. "
              "Intentional overlaps may be useful; physical reach is not measured.",
              wraplength=740,justify="left").pack(anchor="w",pady=(4,8))
    boards=ttk.Frame(body)
    boards.pack(fill="both",expand=True)
    boards.columnconfigure(0,weight=1,uniform="boards")
    boards.columnconfigure(1,weight=1,uniform="boards")
    boards.rowconfigure(0,weight=1)
    views=[]
    for index,title in enumerate(("Current layout","Proposed grid")):
        frame=ttk.LabelFrame(boards,text=title,padding=6)
        frame.grid(row=0,column=index,sticky="nsew",padx=4)
        canvas=tk.Canvas(frame,bg="#102238",height=210,highlightthickness=0)
        canvas.pack(fill="both",expand=True)
        views.append(canvas)
    color_index=next(i for i,a in enumerate(proposal.before) if a.color==color)
    selected=tk.IntVar(win,value=color_index)
    picker=ttk.Frame(body)
    picker.pack(fill="x",pady=(8,0))
    for i,a in enumerate(proposal.before):
        ttk.Radiobutton(picker,text="Primary object" if a.color==0 else "Secondary object",
                        value=i,variable=selected).pack(side="left",padx=4)
    status=tk.StringVar(win)
    ttk.Label(body,textvariable=status,wraplength=740,justify="left").pack(anchor="w",pady=6)
    def paint(*_):
        index=selected.get()
        for canvas,a,m in zip(views,(proposal.before[index],proposal.after[index]),(model,proposal.proposed)):
            canvas.delete("all")
            w,h=max(1,canvas.winfo_width()),max(1,canvas.winfo_height())
            for cell in a.cells:
                l,t,r,b=cell.rectangle
                canvas.create_rectangle(l*w,t*h,r*w,b*h,
                     fill="#b97828" if cell.count>1 else "#287b68",outline="")
            for row in a.rows:
                if row.enabled:
                    l,t,r,b=m.geometry(a.color)[row.name]
                    canvas.create_rectangle(l*w,t*h,r*w,b*h,outline="white")
                    if (r-l)*w>30 and (b-t)*h>14:
                        canvas.create_text((l+r)*w/2,(t+b)*h/2,text=row.name,fill="white")
        lines=[]
        for a,b in zip(proposal.before,proposal.after):
            lines.append(f"{'Primary' if a.color==0 else 'Secondary'}: "
                         f"overlap {100*a.overlap:.1f}% → {100*b.overlap:.1f}%; "
                         f"reachable actions {len(a.available_actions)} → {len(b.available_actions)}.")
        if not proposal.changed:
            lines.append("No positive-area conflict found; the existing geometry is preserved.")
        else:
            lines.append(f"{len(proposal.changed)} zone(s) would move: "+", ".join(proposal.changed)+".")
        if proposal.shared and len(proposal.before)==2:
            lines.append("Shared geometry: both objects are included in the comparison.")
        lines.append("Nothing has been applied. Close to keep the original layout.")
        status.set("\n".join(lines))
    for canvas in views:
        canvas.bind("<Configure>",paint)
    selected.trace_add("write",paint)
    actions=ttk.Frame(body)
    actions.pack(fill="x")
    def apply():
        from anything_plays.ui_control_playground import snapshot_playground
        try:
            if (getattr(app,"_calibration_window",None) is not None
                    or routing_signature(snapshot_playground(app))!=baseline):
                status.set("Layout or routing changed. Close and reopen the playground.")
                return
            if app.apply_portable_controls(
                    model.system,proposal.proposed.profile,layout_repair=(baseline,color)):
                # Retire all stale detached views after successful application.
                playground=parent.master
                playground.destroy()
                app._control_playground_window=None
        except (KeyError,ValueError,TypeError,tk.TclError):
            status.set("Cannot apply this proposal. Reopen the playground and check settings.")
    if app is not None and callable(getattr(app,"apply_portable_controls",None)):
        ttk.Button(actions,text="Apply reviewed layout…",command=apply,
                   state="normal" if proposal.changed else "disabled").pack(side="left")
    ttk.Button(actions,text="Close preview",command=win.destroy).pack(side="right")
    win.bind("<Escape>",lambda _e:win.destroy())
    paint()
    return win
