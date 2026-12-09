"""Read-only visual explanation of zone precedence and available actions."""
import tkinter as tk
from tkinter import ttk

from anything_plays.layout_audit import audit_layout


def show_layout_audit(parent,model,*,app=None):
    existing=getattr(parent,"_layout_audit",None)
    if existing is not None and existing.winfo_exists():
        existing.lift()
        return existing
    win=tk.Toplevel(parent)
    parent._layout_audit=win
    win.transient(parent)
    win.title("Control layout inspector")
    win.geometry("780x660")
    win.minsize(570,520)
    body=ttk.Frame(win,padding=12)
    body.pack(fill="both",expand=True)
    ttk.Label(body,text="Find hidden and conflicting camera zones",
              font=("TkDefaultFont",14,"bold")).pack(anchor="w")
    ttk.Label(body,text="First enabled zone wins. Coverage is geometric area, not "
              "measured camera accuracy. Shared borders have zero area; intentional "
              "overlaps or missing actions may be appropriate for your setup.",
              wraplength=700).pack(anchor="w",pady=(4,8))
    choice=tk.IntVar(win,value=0)
    selector=ttk.Frame(body)
    selector.pack(fill="x")
    ttk.Radiobutton(selector,text="Primary object",variable=choice,value=0).pack(side="left")
    ttk.Radiobutton(selector,text="Secondary object",variable=choice,value=1,
                    state="normal" if model.secondary_enabled else "disabled").pack(side="left",padx=12)
    summary=tk.StringVar(win)
    ttk.Label(body,textvariable=summary,wraplength=700,justify="left").pack(anchor="w",pady=5)
    board=tk.Canvas(body,background="#102238",height=175,highlightthickness=0)
    board.pack(fill="x",pady=4)
    ttk.Label(body,text="Green: single-zone coverage   •   Amber: overlapping zones   •   Dark: no zone",
              wraplength=700).pack(anchor="w")
    holder=ttk.Frame(body)
    holder.pack(fill="both",expand=True,pady=5)
    columns=("zone","action","retained","state","blocked")
    table=ttk.Treeview(holder,columns=columns,show="headings",height=7,selectmode="browse")
    for col,label,width in (
        ("zone","Zone",85),("action","Action",85),("retained","Reachable",92),
        ("state","Status",130),("blocked","Earlier winning zones",200)):
        table.heading(col,text=label)
        table.column(col,width=width,minwidth=55,anchor="w")
    scroll=ttk.Scrollbar(holder,orient="vertical",command=table.yview)
    table.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right",fill="y")
    table.pack(side="left",fill="both",expand=True)
    detail=tk.StringVar(win,value="Select a zone for its details.")
    ttk.Label(body,textvariable=detail,wraplength=700,justify="left").pack(anchor="w",pady=4)
    report=audit_layout(model)
    by_id={}
    def paint(*_):
        board.delete("all")
        w,h=max(1,board.winfo_width()),max(1,board.winfo_height())
        for cell in report.cells:
            l,t,r,b=cell.rectangle
            board.create_rectangle(l*w,t*h,r*w,b*h,fill="#b97828" if cell.count>1 else "#287b68",outline="")
        for row in report.rows:
            if not row.enabled:
                continue
            l,t,r,b=model.geometry(report.color)[row.name]
            board.create_rectangle(l*w,t*h,r*w,b*h,outline="#f4f6f8",dash=(3,3) if row.shadowed else ())
            if (r-l)*w>35 and (b-t)*h>14:
                board.create_text((l+r)*w/2,(t+b)*h/2,text=row.name,fill="white")
    def percent(value):
        return "<0.1%" if 0 < value < .001 else f"{100*value:.1f}%"
    def refresh(*_):
        nonlocal report
        report=audit_layout(model,choice.get())
        for item in table.get_children():
            table.delete(item)
        by_id.clear()
        for row in report.rows:
            state=("Disabled" if not row.enabled else "Fully shadowed" if row.shadowed
                   else "Partly shadowed" if row.blocked_by else
                   "Wins overlap" if row.overlaps else "Clear")
            key=table.insert("","end",values=(row.name,row.action,
                    percent(row.retained_fraction) if row.enabled else "–",state,
                    ", ".join(row.blocked_by) or "–"))
            by_id[key]=row
        missing=", ".join(report.absent_actions) or "none"
        summary.set(f"Player {report.port+1} • covered: {percent(report.covered)} • "
                    f"overlap: {percent(report.overlap)} • uncovered: {percent(1-report.covered)}.\n"
                    + ("Requested player port unavailable. " if report.port_blocked else "")
                    + f"Actions not reachable by this object: {missing}.")
        detail.set("Select a zone for its details. The inspection never changes mappings.")
        paint()
    def select(*_):
        selected=table.selection()
        if not selected or selected[0] not in by_id:
            return
        row=by_id[selected[0]]
        detail.set(f"{row.name}: {percent(row.nominal)} of the frame nominal, "
                   f"{percent(row.reachable)} first-hit area. "
                   f"Overlaps: {', '.join(row.overlaps) or 'none'}. "
                   f"Earlier winners: {', '.join(row.blocked_by) or 'none'}.")
    choice.trace_add("write",refresh)
    board.bind("<Configure>",paint)
    table.bind("<<TreeviewSelect>>",select)
    actions=ttk.Frame(body)
    actions.pack(fill="x")
    def preview_repair():
        from anything_plays.ui_layout_repair import show_layout_repair
        show_layout_repair(win,model,choice.get(),app=app)
    ttk.Button(actions,text="Preview conflict repair…",command=preview_repair).pack(side="left")
    ttk.Button(actions,text="Close",command=win.destroy).pack(side="right")
    win.bind("<Escape>",lambda _e:win.destroy())
    refresh()
    return win
