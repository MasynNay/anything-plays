"""Read-only diagnostic summary of synthetic comparison observations."""
import tkinter as tk
from tkinter import ttk, filedialog

from anything_plays.tracking_diagnostic_report import build_report, export_report, EXTENSION


def show_tracking_report(parent, results, system):
    results = tuple(results)
    report = build_report(results, system)
    existing = getattr(parent, "_tracking_report", None)
    if existing is not None and existing.winfo_exists():
        existing.destroy()
    win = tk.Toplevel(parent)
    parent._tracking_report = win
    win.title("Synthetic tracking diagnostics")
    win.transient(parent)
    win.geometry("680x520")
    win.minsize(520, 390)
    body = ttk.Frame(win, padding=12)
    body.pack(fill="both", expand=True)
    ttk.Label(body, text="Synthetic tracking diagnostics",
              font=("TkDefaultFont", 15, "bold")).pack(anchor="w")
    ttk.Label(body, text="Generated observations only — not measured camera accuracy, "
              "game latency or complete reachability.", wraplength=490).pack(anchor="w", pady=4)
    page_text = ", ".join(str(p) for p in report["pages"])
    summary = (f"Pages: {page_text} · {report['observations']} observations\n"
               f"Differing observations: {report['different_observations']} · "
               f"Port differences P1/P2: {report['port_differences'][0]}/{report['port_differences'][1]}\n"
               f"Suppressed detections A/B: {report['suppressed'][0]}/{report['suppressed'][1]}")
    probe = report["probe"]
    if probe is not None:
        unit = "crossings" if probe.get("kind") == "boundary" else "positions"
        summary += (f"\nColor {probe['color']}: {probe['sampled_positions']}/{probe['total_positions']} "
                    f"{unit} sampled · {probe['total_pages']} planned pages\n"
                    f"No-witness zones: {probe['no_witness_count']} · "
                    f"Unavailable layouts: {probe['unavailable_layout_count']}")
        if probe.get("kind") == "boundary":
            summary += (f"\nConfirmed action changes A/B: {probe['confirmed_crossings'][0]}/"
                        f"{probe['confirmed_crossings'][1]} · budget omissions: {probe['omitted_crossings']}")
    ttk.Label(body, text=summary, justify="left", wraplength=490).pack(anchor="w", pady=5)
    holder = ttk.Frame(body)
    holder.pack(fill="both", expand=True)
    table = ttk.Treeview(holder, columns=("layout","port","action","candidate","confirmed"),
                         show="headings", height=7)
    for key, label, width in (("layout","Layout",60),("port","Player",60),
                               ("action","Action",110),("candidate","Candidate",90),
                               ("confirmed","Confirmed",90)):
        table.heading(key, text=label)
        table.column(key, width=width, minwidth=40, anchor="center")
    scroll = ttk.Scrollbar(holder, orient="vertical", command=table.yview)
    table.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right", fill="y")
    table.pack(side="left", fill="both", expand=True)
    for port in report["coverage"]:
        for entry in port["actions"]:
            table.insert("", "end", values=(port["layout"], port["player"], entry["action"],
                                             entry["candidate"], entry["confirmed"]))
    message = tk.StringVar(win, value="Export includes aggregate counts and console type only, "
                                       "not coordinates, preset names, paths or device data.")
    ttk.Label(body, textvariable=message, wraplength=490).pack(anchor="w", pady=6)

    def save():
        path = filedialog.asksaveasfilename(parent=win, defaultextension=EXTENSION,
                                            initialfile="tracking"+EXTENSION,
                                            filetypes=(("Tracking report", "*.apreport.json"),))
        if not path:
            return
        try:
            export_report(path, results, system)
        except FileExistsError:
            message.set("Choose a new filename; existing files are never replaced.")
        except (OSError, ValueError, TypeError):
            message.set("Could not export the report. Check storage and filename.")
        else:
            message.set("Aggregate diagnostic report exported.")

    controls = ttk.Frame(body)
    controls.pack(fill="x")
    ttk.Button(controls, text="Export report…", command=save).pack(side="left")
    ttk.Button(controls, text="Close", command=win.destroy).pack(side="right")
    win.bind("<Escape>", lambda _event: win.destroy())
    return win
