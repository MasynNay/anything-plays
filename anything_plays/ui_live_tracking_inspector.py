"""Opt-in tracking explanation, refreshed independently of gameplay rendering."""
import tkinter as tk
from tkinter import ttk

from anything_plays.live_tracking_inspector import TrackingInspector


def show_live_tracking_inspector(app):
    existing=getattr(app,"_live_tracking_window",None)
    if existing is not None and existing.winfo_exists():
        existing.lift()
        return existing
    win=tk.Toplevel(app.root)
    win.transient(app.root)
    win.title("Live tracking inspector")
    win.geometry("650x500")
    win.minsize(480,390)
    body=ttk.Frame(win,padding=14)
    body.pack(fill="both",expand=True)
    ttk.Label(body,text="Understand what your objects are doing",
              font=("TkDefaultFont",14,"bold")).pack(anchor="w")
    ttk.Label(body,text="Open this panel to observe routing. Closing it disables collection. "
              "It never starts a camera, arms controls, stores images or changes settings.",
              wraplength=590,justify="left").pack(anchor="w",pady=(5,10))
    probe=TrackingInspector()
    status=tk.StringVar(win,value="Waiting for a processed camera or reference preview.")
    ttk.Label(body,textvariable=status,wraplength=590,justify="left",
              font=("TkDefaultFont",10,"bold")).pack(anchor="w")
    detection=tk.StringVar(win,value="No observation yet.")
    ttk.Label(body,textvariable=detection,wraplength=590,justify="left").pack(anchor="w",pady=7)
    routing=ttk.LabelFrame(body,text="Routing decision",padding=8)
    routing.pack(fill="x")
    columns=("player","candidate","eligible")
    table=ttk.Treeview(routing,columns=columns,show="headings",height=2)
    for name,label,width in (("player","Port",65),("candidate","Candidate actions",230),
                             ("eligible","Eligible after confirmation",230)):
        table.heading(name,text=label)
        table.column(name,width=width,minwidth=60,anchor="w")
    table.insert("","end",iid="p1",values=("P1","–","–"))
    table.insert("","end",iid="p2",values=("P2","–","–"))
    table.pack(fill="x")
    explanation=tk.StringVar(win)
    ttk.Label(body,textvariable=explanation,wraplength=590,justify="left").pack(anchor="w",pady=8)
    totals=tk.StringVar(win)
    ttk.Label(body,textvariable=totals,wraplength=590,justify="left").pack(anchor="w",pady=4)
    job=None
    last=None

    def refresh():
        nonlocal job,last
        job=None
        if getattr(app,"_tracking_inspector",None) is not probe:
            status.set("Inspector unavailable. Close and reopen to retry.")
            return
        sample=probe.latest
        token=(probe.epoch,probe.observations,sample)
        if token!=last:
            last=token
            if sample is None:
                status.set("Waiting for a processed camera or reference preview.")
                detection.set("No observation yet.")
                explanation.set("No current routing decision. Stop and reset retire old observations.")
                for key in ("p1","p2"):
                    table.item(key,values=(key.upper(),"–","–"))
            else:
                state="Camera" if sample.source=="camera" else "Reference/preview"
                status.set(f"{state} • {'Controls armed' if sample.armed else 'Preview only'}")
                detection.set(f"Detected before guard: primary {sample.primary}, secondary {sample.secondary}. "
                              f"Suppressed detections: {sample.suppressed}. Outside enabled zones: {sample.outside}.")
                for i,key in enumerate(("p1","p2")):
                    table.item(key,values=(key.upper(),", ".join(sample.candidates[i]) or "idle",
                                          ", ".join(sample.eligible[i]) or "idle"))
                notes=[]
                if not sample.armed:
                    notes.append("Preview does not send camera actions.")
                if sample.pending:
                    notes.append(f"{sample.pending} candidate action(s) not yet eligible; "
                                 f"confirmation threshold {sample.confirmation} observation(s).")
                if sample.shuffle:
                    notes.append("Shuffle detected; the layout may have changed.")
                if sample.secondary_blocked:
                    notes.append("Requested Player 2 is unavailable for this console/backend.")
                if sample.pulse:
                    notes.append("Classic pulse cooldown and actual native delivery are not measured.")
                notes.append("Eligible actions are routing decisions, not proof of game input delivery.")
                explanation.set(" ".join(notes))
            totals.set(f"Since reset/Stop: {probe.observations} observations · {probe.no_targets} with no detections · "
                       f"{probe.suppressed} suppressed detections · {probe.outside} outside-zone detections · "
                       f"{probe.pending} unconfirmed button-observations.")
        job=win.after(250,refresh)

    def reset():
        probe.clear()

    def retire(_event=None):
        nonlocal job
        if _event is not None and _event.widget is not win:
            return
        if job is not None:
            try:
                win.after_cancel(job)
            except tk.TclError:
                pass
            job=None
        if getattr(app,"_tracking_inspector",None) is probe:
            app._tracking_inspector=None
        probe.clear()
        if getattr(app,"_live_tracking_window",None) is win:
            app._live_tracking_window=None

    def close():
        retire()
        win.destroy()

    footer=ttk.Frame(body)
    footer.pack(fill="x",side="bottom",pady=(9,0))
    ttk.Button(footer,text="Reset observations",command=reset).pack(side="left")
    ttk.Button(footer,text="Close",command=close).pack(side="right")
    win.protocol("WM_DELETE_WINDOW",close)
    win.bind("<Escape>",lambda _e:close())
    win.bind("<Destroy>",retire,add="+")
    app._tracking_inspector=probe
    app._live_tracking_window=win
    refresh()
    return win
