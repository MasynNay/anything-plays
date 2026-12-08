"""Local comparison of two synthetic routing configurations; no live writes."""
import tkinter as tk
from tkinter import ttk

from anything_plays.control_scenarios import SCENARIOS, run_scenario


def show_scenario_lab(parent, model):
    existing = getattr(parent, "_scenario_lab", None)
    if existing is not None and existing.winfo_exists():
        existing.lift()
        return existing
    window = tk.Toplevel(parent)
    parent._scenario_lab = window
    window.transient(parent)
    window.title("Synthetic tracking scenario lab")
    window.geometry("760x560")
    window.minsize(590,460)
    body = ttk.Frame(window,padding=12)
    body.pack(fill="both",expand=True)
    ttk.Label(body,text="Compare tracking settings on identical simulated movement",
              wraplength=700,font=("TkDefaultFont",13,"bold")).pack(anchor="w")
    ttk.Label(body,text="One synthetic target per color. No camera accuracy, real timing, "
              "pulse cooldown, or game input is measured. Settings are never applied.",
              wraplength=690).pack(anchor="w",pady=(4,9))
    labels = {title:key for key,title in SCENARIOS}
    scenario = tk.StringVar(window,value=SCENARIOS[0][1])
    picker = ttk.Frame(body)
    picker.pack(fill="x")
    ttk.Label(picker,text="Scenario").pack(side="left")
    ttk.Combobox(picker,textvariable=scenario,values=tuple(labels),
                 state="readonly",width=26).pack(side="left",padx=8,fill="x",expand=True)
    settings = ttk.Frame(body)
    settings.pack(fill="x",pady=6)
    compare = tk.StringVar(window,value=str(min(5,model.frames+1) if model.frames<5 else 1))
    guard_a = model.profile.get("cross_color_guard") is True
    guard_b = tk.BooleanVar(window,value=guard_a)
    ttk.Label(settings,text=f"Current: {model.frames} observation(s)").pack(side="left",padx=(0,12))
    ttk.Label(settings,text="Compare:").pack(side="left")
    ttk.Combobox(settings,textvariable=compare,values=("1","2","3","4","5"),
                 width=4,state="readonly").pack(side="left",padx=4)
    ttk.Checkbutton(settings,text="Comparison overlap guard",variable=guard_b).pack(side="left")
    status = tk.StringVar(window,value="Choose a scenario, then Run comparison.")
    ttk.Label(body,textvariable=status,wraplength=690,justify="left").pack(anchor="w",pady=5)
    table_holder=ttk.Frame(body)
    table_holder.pack(fill="both",expand=True)
    columns=("step","phase","raw_a","out_a","raw_b","out_b","guard")
    table=ttk.Treeview(table_holder,columns=columns,show="headings",height=11)
    for name,label,width in (
        ("step","#",36),("phase","Phase",112),("raw_a","Current candidate",118),
        ("out_a","Current confirmed",118),("raw_b","Compare candidate",118),
        ("out_b","Compare confirmed",118),("guard","Suppressed A/B",90)):
        table.heading(name,text=label)
        table.column(name,width=width,minwidth=40,anchor="center")
    scroll=ttk.Scrollbar(table_holder,orient="vertical",command=table.yview)
    table.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right",fill="y")
    table.pack(side="left",fill="both",expand=True)
    def keys(ports):
        return " / ".join(",".join(p) or "–" for p in ports)
    def run():
        for item in table.get_children():
            table.delete(item)
        try:
            key=labels[scenario.get()]
            a=run_scenario(model,key,model.frames,guard=guard_a)
            b=run_scenario(model,key,int(compare.get()),guard=guard_b.get())
        except (KeyError,ValueError,TypeError,tk.TclError) as exc:
            # Errors from this bounded scenario model contain no paths or frames.
            status.set(str(exc))
            return
        for i,(one,two) in enumerate(zip(a.rows,b.rows),1):
            table.insert("","end",values=(i,one.phase,keys(one.raw),keys(one.confirmed),
                keys(two.raw),keys(two.confirmed),f"{one.suppressed}/{two.suppressed}"))
        status.set(
            f"Current / comparison: confirmed button-observations "
            f"{a.confirmed_observations}/{b.confirmed_observations}; "
            f"unconfirmed candidate observations {a.delayed_button_observations}/{b.delayed_button_observations}; "
            f"suppressed detections {a.suppressed_detections}/{b.suppressed_detections}. "
            f"Confirmed buttons absent from candidate set: {a.release_violations}/{b.release_violations}. "
            "Each cell lists P1 / P2. Counts are not game-frame timing."
        )
        if any(row.secondary_blocked for row in a.rows):
            status.set(status.get()+" Player 2 is unavailable on this console/backend.")
    actions=ttk.Frame(body)
    actions.pack(fill="x",pady=(9,0))
    ttk.Button(actions,text="Run comparison",command=run).pack(side="left")
    ttk.Button(actions,text="Close",command=window.destroy).pack(side="right")
    window.bind("<Escape>",lambda _e:window.destroy())
    return window
