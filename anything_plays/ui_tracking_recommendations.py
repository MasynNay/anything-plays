"""Read-only configuration advice and synthetic confirmation trade-offs."""
import tkinter as tk
from tkinter import ttk

from anything_plays.tracking_recommendations import review_configuration


def show_tracking_recommendations(parent, model):
    existing = getattr(parent, "_tracking_recommendations", None)
    if existing is not None and existing.winfo_exists():
        existing.destroy()
    review = review_configuration(model)
    win = tk.Toplevel(parent)
    parent._tracking_recommendations = win
    win.transient(parent)
    win.title("Tracking configuration review")
    win.geometry("850x650")
    win.minsize(620, 520)
    body = ttk.Frame(win, padding=12)
    body.pack(fill="both", expand=True)
    ttk.Label(body, text="Tracking configuration review",
              font=("TkDefaultFont", 15, "bold")).pack(anchor="w")
    ttk.Label(body, text="Review the opening snapshot. Advice is optional; intentional "
              "overlap and missing actions may be appropriate. Nothing is applied or saved.",
              wraplength=580).pack(anchor="w", pady=5)
    holder = ttk.Frame(body)
    holder.pack(fill="both", expand=True)
    findings = ttk.Treeview(holder, columns=("category","scope","evidence"),
                            show="headings", height=6, selectmode="browse")
    for col, title, width in (("category","Finding",145),("scope","Scope",130),
                             ("evidence","Evidence",360)):
        findings.heading(col,text=title)
        findings.column(col,width=width,minwidth=70,anchor="w")
    scroll=ttk.Scrollbar(holder,orient="vertical",command=findings.yview)
    findings.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right",fill="y")
    findings.pack(side="left",fill="both",expand=True)
    for i, item in enumerate(review.findings):
        findings.insert("","end",iid=str(i),values=(item.category,item.scope,item.evidence))
    detail=tk.StringVar(win,value="Select a finding to review the evidence and optional next action.")
    ttk.Label(body,textvariable=detail,wraplength=580,justify="left").pack(anchor="w",pady=8)
    def selected(_event=None):
        ids=findings.selection()
        if ids:
            item=review.findings[int(ids[0])]
            detail.set(item.evidence+"\n"+item.suggestion)
    findings.bind("<<TreeviewSelect>>",selected)
    ttk.Label(body,text=f"Confirmation preview · Current: {review.current_frames} observations",
              font=("TkDefaultFont",11,"bold")).pack(anchor="w",pady=(6,3))
    ttk.Label(body,text="Identical generated brief and held primary targets at thresholds 1–5. "
              "Counts are candidate/confirmed actions, not measured latency.",
              wraplength=580).pack(anchor="w")
    preview=ttk.Treeview(body,columns=("frames","brief","held","release"),
                         show="headings",height=5,selectmode="none")
    for col,title,width in (("frames","Threshold",100),("brief","Brief C / confirmed",155),
                            ("held","Held C / confirmed",155),("release","Release violations",130)):
        preview.heading(col,text=title)
        preview.column(col,width=width,minwidth=65,anchor="center")
    preview.pack(fill="x",pady=5)
    for row in review.confirmation:
        label=str(row.frames)+(" (current)" if row.frames==review.current_frames else "")
        preview.insert("","end",values=(label,f"{row.brief_candidates}/{row.brief_confirmed}",
                         f"{row.sustained_candidates}/{row.sustained_confirmed}",row.release_violations))
    if not review.confirmation:
        ttk.Label(body,text="Confirmation preview unavailable for this layout.").pack(anchor="w")
    ttk.Label(body,text="Use the existing Layout inspector or Scenario lab to investigate. "
              "Physical camera testing is required before deciding on settings.",
              wraplength=580).pack(anchor="w",pady=5)
    controls=ttk.Frame(body)
    controls.pack(fill="x")
    def layout():
        from anything_plays.ui_layout_audit import show_layout_audit
        show_layout_audit(win,model)
    def scenario():
        from anything_plays.ui_scenario_lab import show_scenario_lab
        show_scenario_lab(win,model)
    ttk.Button(controls,text="Layout inspector",command=layout).pack(side="left")
    ttk.Button(controls,text="Scenario lab",command=scenario).pack(side="left",padx=4)
    ttk.Button(controls,text="Close",command=win.destroy).pack(side="right")
    win.bind("<Escape>",lambda _event:win.destroy())
    return win
