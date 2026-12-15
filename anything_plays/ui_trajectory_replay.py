"""Visual replay of a completed synthetic comparison; never dispatches input."""
import tkinter as tk
from tkinter import ttk

from anything_plays.trajectory_replay import ReplayCursor, action_coverage


def show_trajectory_replay(parent, result):
    existing = getattr(parent, "_trajectory_replay", None)
    if existing is not None and existing.winfo_exists():
        existing.lift()
        return existing
    cursor = ReplayCursor(result)
    win = tk.Toplevel(parent)
    parent._trajectory_replay = win
    win.transient(parent)
    win.title("Synthetic trajectory replay")
    win.geometry("780x650")
    win.minsize(550, 500)
    body = ttk.Frame(win, padding=12)
    body.pack(fill="both", expand=True)
    ttk.Label(body, text="Trajectory replay", font=("TkDefaultFont", 16, "bold")).pack(anchor="w")
    ttk.Label(body, text="Frozen comparison results. Playback speed is for viewing only; "
              "these are generated observations, not measured game latency.",
              wraplength=520, justify="left").pack(anchor="w", pady=(4, 8))
    board = tk.Canvas(body, background="#17283c", height=170, highlightthickness=0)
    board.pack(fill="x")
    heading = tk.StringVar(win)
    ttk.Label(body, textvariable=heading).pack(anchor="w", pady=4)
    controls = ttk.Frame(body)
    controls.pack(fill="x")
    index = tk.IntVar(win, value=1)
    delay = tk.StringVar(win, value="250")
    detail = tk.StringVar(win)
    ttk.Label(body, textvariable=detail, wraplength=530,
              justify="left").pack(anchor="w", pady=5)
    pending = None
    retired = False
    syncing = False

    def paint(_event=None):
        if retired:
            return
        row = cursor.current
        w, h = max(1, board.winfo_width()), max(1, board.winfo_height())
        board.delete("all")
        for fraction in (1/3, 2/3):
            board.create_line(w*fraction, 0, w*fraction, h, fill="#52677e", dash=(3, 3))
            board.create_line(0, h*fraction, w, h*fraction, fill="#52677e", dash=(3, 3))
        for color, shade in enumerate(("#60a5fa", "#f472b6")):
            previous = None
            for past in cursor.rows[:cursor.index+1]:
                point = past.positions[color]
                if point is None:
                    previous = None
                    continue
                xy = (point[0]*w, point[1]*h)
                if previous is not None:
                    board.create_line(*previous, *xy, fill=shade, width=2, dash=(3, 3))
                previous = xy
            point = row.positions[color]
            if point is not None:
                x, y = point[0]*w, point[1]*h
                radius = 9 + color*5
                board.create_oval(x-radius, y-radius, x+radius, y+radius,
                                  outline=shade, width=3)
                board.create_text(x, y-19-color*12, text=f"Color {color+1}", fill=shade)
        heading.set(f"Observation {cursor.index+1} / {len(cursor.rows)} · {row.phase}")
        def ports(observation):
            return " | ".join(f"P{i+1}: {', '.join(actions) or 'idle'}"
                              for i, actions in enumerate(observation.confirmed))
        detail.set(f"A — {ports(row.left)}\nB — {ports(row.right)}\n"
                   f"Suppressed detections A/B: {row.left.suppressed}/{row.right.suppressed}")

    def pause():
        nonlocal pending
        if pending is not None:
            try:
                win.after_cancel(pending)
            except tk.TclError:
                pass
            pending = None
        if not retired:
            play.configure(text="Play")

    def seek(value):
        nonlocal syncing
        if retired:
            return
        cursor.seek(value)
        syncing = True
        try:
            index.set(cursor.index+1)
        finally:
            syncing = False
        paint()

    def scrub(value):
        if syncing or retired:
            return
        pause()
        seek(int(float(value))-1)

    def tick():
        nonlocal pending
        pending = None
        if retired:
            return
        seek(cursor.index+1)
        if cursor.finished:
            pause()
        else:
            pending = win.after(int(delay.get()), tick)

    def toggle():
        nonlocal pending
        if pending is not None:
            pause()
            return
        if cursor.finished:
            seek(0)
        if cursor.finished:
            return
        play.configure(text="Pause")
        pending = win.after(int(delay.get()), tick)

    def step(amount):
        pause()
        seek(cursor.index+amount)

    ttk.Button(controls, text="Previous", command=lambda: step(-1)).pack(side="left")
    play = ttk.Button(controls, text="Play", command=toggle)
    play.pack(side="left", padx=4)
    ttk.Button(controls, text="Next", command=lambda: step(1)).pack(side="left")
    ttk.Button(controls, text="Restart", command=lambda: (pause(), seek(0))).pack(side="left", padx=4)
    ttk.Label(controls, text="Viewing interval (ms)").pack(side="left", padx=(8, 2))
    ttk.Combobox(controls, textvariable=delay, values=("100", "250", "500", "1000"),
                 state="readonly", width=6).pack(side="left")
    ttk.Scale(body, from_=1, to=max(2, len(cursor.rows)), variable=index,
              command=scrub).pack(fill="x", pady=4)
    ttk.Label(body, text="Action coverage — counts of observed candidates and confirmed actions",
              wraplength=520).pack(anchor="w", pady=(8, 4))
    holder = ttk.Frame(body)
    holder.pack(fill="both", expand=True)
    table = ttk.Treeview(holder, columns=("layout","port","action","candidate","confirmed"),
                         show="headings", height=6)
    for col, title, width in (("layout","Layout",60),("port","Port",60),("action","Action",120),
                              ("candidate","Candidate",95),("confirmed","Confirmed",95)):
        table.heading(col, text=title)
        table.column(col, width=width, minwidth=45, anchor="center")
    scroll = ttk.Scrollbar(holder, orient="vertical", command=table.yview)
    table.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right", fill="y")
    table.pack(side="left", fill="both", expand=True)
    for i, entries in enumerate(action_coverage(result)):
        for entry in entries:
            table.insert("", "end", values=("AB"[i//2], f"P{i%2+1}", entry.action,
                                             entry.candidate, entry.confirmed))
    ttk.Label(body, text="Only actions observed in this recipe are listed; missing actions "
              "are not proof of unreachable zones.", wraplength=520).pack(anchor="w", pady=4)

    def retire(event=None):
        nonlocal retired
        if event is not None and event.widget is not win:
            return
        retired = True
        pause()
        if getattr(parent, "_trajectory_replay", None) is win:
            parent._trajectory_replay = None

    def close():
        retire()
        win.destroy()

    ttk.Button(body, text="Close", command=close).pack(anchor="e")
    win.protocol("WM_DELETE_WINDOW", close)
    win.bind("<Escape>", lambda _event: close())
    win.bind("<Destroy>", retire, add="+")
    board.bind("<Configure>", paint)
    paint()
    return win
