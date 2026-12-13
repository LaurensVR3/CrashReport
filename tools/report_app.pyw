"""CrashReport desktop tool (D26): one window to make LFM report videos and file them.

Started from the desktop icon (tools/make_shortcut.ps1). Lists the races in the app's race logs; one button
records every race that still needs videos (OBS is started and configured if needed, D27; AC plays the
replay with the report view, D18); then a card per video gives what LFM's form asks for and an assisted
YouTube upload (D28). It never picks the opponent, turn, category or reason, and never submits anything.
"""
import ctypes
import os
import queue
import shutil
import subprocess
import sys
import threading
import tkinter as tk
import traceback
import webbrowser
from datetime import datetime, timezone
from pathlib import Path
from tkinter import font as tkfont
from tkinter import messagebox, ttk

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_package  # noqa: E402
import obs_control  # noqa: E402
import races  # noqa: E402

YOUTUBE_UPLOAD = "https://www.youtube.com/upload"
SECONDS_PER_INCIDENT, SECONDS_PER_RACE = 110, 60


def local(dt: datetime) -> str:
    return dt.astimezone().strftime("%a %d %b %H:%M")


def left(deadline: datetime) -> str:
    hours = (deadline - datetime.now(timezone.utc)).total_seconds() / 3600
    return "closed" if hours <= 0 else f"{hours:.0f} h left" if hours >= 1 else f"{hours * 60:.0f} min left"


class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.queue: queue.Queue = queue.Queue()
        self.busy = False
        if not races.SETTINGS.is_file():
            shutil.copyfile(races.SETTINGS.with_name("settings.example.ini"), races.SETTINGS)
        self.out = races.output_dir(races.read_settings())
        self.replay_dir = races.documents() / "Assetto Corsa" / "replay" / "temp"
        self.races: list[races.Race] = []

        root.title("CrashReport")
        w, h = root.winfo_screenwidth(), root.winfo_screenheight()
        root.geometry(f"{min(w - 80, max(1000, w // 2))}x{int(h * 0.8)}+40+40")
        style = ttk.Style()
        line = tkfont.nametofont("TkDefaultFont").metrics("linespace")
        style.configure("Treeview", rowheight=int(line * 1.6))  # rows fit their text on scaled screens
        style.configure("Title.TLabel", font=("Segoe UI", 16, "bold"))
        style.configure("Big.TButton", font=("Segoe UI", 11, "bold"), padding=(14, 8))
        style.configure("Warn.TLabel", foreground="#b00020", font=("Segoe UI", 10, "bold"))
        style.configure("Muted.TLabel", foreground="#555555")
        style.configure("Card.TLabelframe.Label", font=("Segoe UI", 10, "bold"))

        top = ttk.Frame(root, padding=(14, 12, 14, 4))
        top.pack(fill="x")
        ttk.Label(top, text="CrashReport", style="Title.TLabel").pack(side="left")
        ttk.Label(top, text="  LFM incident videos", style="Muted.TLabel").pack(side="left", pady=(6, 0))
        self.status = ttk.Label(top, text="", style="Muted.TLabel")
        self.status.pack(side="right")

        races_box = ttk.LabelFrame(root, text="Races", padding=8)
        races_box.pack(fill="x", padx=14, pady=6)
        cols = ("race", "server", "incidents", "state", "deadline")
        self.tree = ttk.Treeview(races_box, columns=cols, show="headings", height=6, selectmode="browse")
        for col, text, width in zip(cols, ("Race", "Server", "Incidents", "Videos", "Report by"), (420, 90, 80, 130, 220)):
            self.tree.heading(col, text=text, anchor="w")
            self.tree.column(col, width=width, anchor="w")
        self.tree.pack(fill="x")
        self.tree.bind("<<TreeviewSelect>>", lambda _: self.show_videos())

        buttons = ttk.Frame(races_box, padding=(0, 8, 0, 0))
        buttons.pack(fill="x")
        self.make_button = ttk.Button(buttons, text="Make report videos", style="Big.TButton", command=self.make_all)
        self.make_button.pack(side="left")
        self.redo_button = ttk.Button(buttons, text="Make again for the selected race", command=self.redo)
        self.redo_button.pack(side="left", padx=8)
        ttk.Button(buttons, text="Refresh", command=self.refresh).pack(side="right")
        ttk.Button(buttons, text="Open videos folder", command=lambda: os.startfile(self.out)).pack(side="right", padx=8)

        self.progress_box = ttk.Frame(root, padding=(14, 4))
        self.progress_text = ttk.Label(self.progress_box, text="", font=("Segoe UI", 10))
        self.progress_text.pack(anchor="w")
        self.progress = ttk.Progressbar(self.progress_box, mode="determinate")
        self.progress.pack(fill="x", pady=4)
        ttk.Label(self.progress_box, text="Recording: do not use the PC (mouse, keyboard) until this says done.",
                  style="Warn.TLabel").pack(anchor="w")

        self.videos_box = ttk.LabelFrame(root, text="Videos", padding=8)
        self.videos_box.pack(fill="both", expand=True, padx=14, pady=(6, 14))
        canvas = tk.Canvas(self.videos_box, highlightthickness=0)
        scroll = ttk.Scrollbar(self.videos_box, orient="vertical", command=canvas.yview)
        self.cards = ttk.Frame(canvas)
        self.cards.bind("<Configure>", lambda _: canvas.configure(scrollregion=canvas.bbox("all")))
        window = canvas.create_window((0, 0), window=self.cards, anchor="nw")
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(window, width=e.width))
        canvas.bind_all("<MouseWheel>", lambda e: canvas.yview_scroll(int(-e.delta / 120), "units"))
        canvas.configure(yscrollcommand=scroll.set)
        canvas.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        root.protocol("WM_DELETE_WINDOW", self.close)
        self.refresh()
        self.root.after(200, self.poll)

    # --- races -------------------------------------------------------------------------------------
    def refresh(self):
        self.races = races.list_races(self.out, self.replay_dir)
        self.tree.delete(*self.tree.get_children())
        labels = {"new": "to make", "videos ready": "ready", "no incidents": "no incidents",
                  "no replay": "replay missing", "window closed": "-"}
        for i, r in enumerate(self.races):
            count = len(r.incidents) if r.state == "new" else len(races.videos_of(self.out, r)) or ""
            self.tree.insert("", "end", iid=str(i), values=(
                r.title, r.server, count, labels.get(r.state, r.state), f"{local(r.deadline)}  ({left(r.deadline)})"))
        todo = self.todo()
        n = sum(len(r.incidents) for r in todo)
        minutes = -(-(n * SECONDS_PER_INCIDENT + len(todo) * SECONDS_PER_RACE) // 60)
        self.make_button.configure(text=f"Make report videos ({n} incident{'s' * (n != 1)}, about {minutes} min)" if n
                                   else "No new incidents", state="normal" if n and not self.busy else "disabled")
        self.redo_button.configure(state="disabled" if self.busy else "normal")
        if self.races and not self.tree.selection():
            ready = next((i for i, r in enumerate(self.races) if r.state == "videos ready"), 0)
            self.tree.selection_set(str(ready))
        self.show_videos()
        self.check_status()

    def todo(self) -> list:
        return [r for r in self.races if r.state == "new"]

    def selected(self):
        sel = self.tree.selection()
        return self.races[int(sel[0])] if sel else None

    def check_status(self):
        problems = []
        if races.find_ac_dir() is None:
            problems.append("Assetto Corsa not found in Steam")
        elif not races.running("steam.exe"):
            problems.append("Steam is not running (needed to record)")
        if obs_control.obs_exe() is None:
            problems.append("OBS Studio is not installed")
        self.status.configure(text="  |  ".join(problems) if problems else "Ready",
                              style="Warn.TLabel" if problems else "Muted.TLabel")

    # --- recording ---------------------------------------------------------------------------------
    def make_all(self):
        self.start(self.todo())

    def redo(self):
        race = self.selected()
        if race is None:
            return
        if race.state == "window closed":
            messagebox.showinfo("CrashReport", "The report window for this race has closed.")
            return
        if race.replay is None:
            messagebox.showinfo("CrashReport", "The autosaved replay of this race is missing.")
            return
        race.incidents_file, race.incidents = races.load_incidents(self.out, race.log)
        if not race.incidents:
            messagebox.showinfo("CrashReport", "No car-to-car incidents of yours in this race.")
            return
        if races.videos_of(self.out, race) and not messagebox.askyesno(
                "CrashReport", "Make the videos of this race again? The current ones are replaced."):
            return
        self.start([race])

    def start(self, todo: list):
        if not todo or self.busy:
            return
        if not races.running("steam.exe"):
            messagebox.showwarning("CrashReport", "Start Steam first: Assetto Corsa needs it to play the replay.")
            return
        if races.running("acs.exe"):
            messagebox.showwarning("CrashReport", "Assetto Corsa is open. Close it first.")
            return
        self.busy = True
        self.make_button.configure(state="disabled")
        self.redo_button.configure(state="disabled")
        self.progress["maximum"] = sum(r.steps for r in todo)
        self.progress["value"] = 0
        self.progress_box.pack(fill="x", after=self.tree.master)
        threading.Thread(target=self.work, args=(todo,), daemon=True).start()

    def work(self, todo: list):
        """Background thread: OBS, then one AC launch per race. Talks to the window only through the queue."""
        started_obs, results, errors = None, [], []
        ac_dir = races.find_ac_dir()
        try:
            if races.running("obs64.exe"):
                port, _ = obs_control.prepare_websocket(races.SETTINGS, obs_running=True)
                if not obs_control.port_open(port):
                    raise RuntimeError("OBS is open but its websocket does not answer. Close OBS and try again: "
                                       "CrashReport starts it itself.")
            else:
                self.queue.put(("progress", 0, "Starting OBS"))
                started_obs = obs_control.start(races.SETTINGS)
            base = 0
            for n, race in enumerate(todo, start=1):
                prefix = f"Race {n} of {len(todo)} ({race.title.strip()})" if len(todo) > 1 else race.title.strip()

                def report(done, text, base=base, prefix=prefix):
                    self.queue.put(("progress", base + done, f"{prefix}: {text}"))
                try:
                    results += races.record_race(race, self.out, ac_dir, False, report)
                except Exception as exc:  # one race failing must not stop the others
                    errors.append(f"{race.title.strip()}: {exc}")
                base += race.steps
        except Exception as exc:
            errors.append(str(exc))
            traceback.print_exc()
        finally:
            if started_obs is not None:
                self.queue.put(("progress", None, "Closing OBS"))
                if not obs_control.stop(started_obs):
                    errors.append("OBS did not close by itself; close it when you like.")
            self.queue.put(("done", results, errors))

    def poll(self):
        try:
            while True:
                msg = self.queue.get_nowait()
                if msg[0] == "progress":
                    if msg[1] is not None:
                        self.progress["value"] = msg[1]
                    self.progress_text.configure(text=msg[2])
                elif msg[0] == "done":
                    self.finished(msg[1], msg[2])
        except queue.Empty:
            pass
        self.root.after(200, self.poll)

    def finished(self, results, errors):
        self.busy = False
        self.progress_box.pack_forget()
        self.refresh()
        bad = [f"{v.name}: {', '.join(p)}" for v, p, _ in results if p]
        if errors or bad:
            messagebox.showerror("CrashReport", "\n\n".join(errors + bad))
        elif results:
            messagebox.showinfo("CrashReport", f"Done: {len(results)} video{'s' * (len(results) != 1)} ready.")

    def close(self):
        if self.busy:
            messagebox.showwarning("CrashReport", "Recording is running. Wait until it says done; AC and OBS "
                                                  "settings are put back at the end.")
            return
        self.root.destroy()

    # --- video cards -------------------------------------------------------------------------------
    def show_videos(self):
        for child in self.cards.winfo_children():
            child.destroy()
        race = self.selected()
        if race is None:
            ttk.Label(self.cards, text="No race logs yet. Race on LFM with the CrashReport app on.",
                      style="Muted.TLabel").pack(anchor="w")
            return
        videos = races.videos_of(self.out, race)
        if not videos:
            text = {"new": "No videos yet: press Make report videos.",
                    "no incidents": "No car-to-car incidents of yours in this race.",
                    "no replay": "AC's autosaved replay of this race is missing (CSP replay autosave on?).",
                    "window closed": "LFM's report window for this race has closed."}.get(race.state, "")
            ttk.Label(self.cards, text=text, style="Muted.TLabel").pack(anchor="w")
            return
        for data in videos:
            self.card(race, data)

    def copy(self, text: str):
        self.root.clipboard_clear()
        self.root.clipboard_append(text)

    def card(self, race, data):
        video = Path(data["video"]["file"])
        inc = data["incident"]
        server = data["race"].get("server_id") or race.server
        deadline = races.parse_utc(data["report_deadline_iso"])
        drivers = [make_package.display(d["name"]) for d in inc["drivers"]]
        box = ttk.LabelFrame(self.cards, text=video.stem, padding=10, style="Card.TLabelframe")
        box.pack(fill="x", pady=(0, 10))

        facts = ttk.Frame(box)
        facts.pack(fill="x")
        for label, value in (("Server", server), ("Lap", inc["lap"]),
                             ("Session time", make_package.clock(inc.get("session_time_s", 0))),
                             ("Report by", f"{local(deadline)} ({left(deadline)})")):
            ttk.Label(facts, text=f"{label}:", style="Muted.TLabel").pack(side="left")
            ttk.Label(facts, text=f" {value}", font=("Segoe UI", 10, "bold")).pack(side="left", padx=(0, 16))
        ttk.Button(facts, text="Copy server", command=lambda: self.copy(server)).pack(side="right")

        ttk.Label(box, text=f"You: {drivers[0]}.   Involved, pick the one you report:", style="Muted.TLabel").pack(anchor="w", pady=(8, 2))
        names = ttk.Frame(box)
        names.pack(fill="x")
        for name in drivers[1:]:
            row = ttk.Frame(names)
            row.pack(side="left", padx=(0, 14))
            ttk.Label(row, text=name).pack(side="left")
            ttk.Button(row, text="Copy", width=6, command=lambda n=name: self.copy(n)).pack(side="left", padx=4)

        msg = ttk.Frame(box)
        msg.pack(fill="x", pady=(8, 0))
        ttk.Label(msg, text="Message draft (edit it: brief, objective, your point of view):",
                  style="Muted.TLabel").pack(side="left")
        ttk.Button(msg, text="Copy", width=6, command=lambda: self.copy(data.get("comment_draft", ""))).pack(side="right")
        draft = ttk.Label(box, text=data.get("comment_draft", ""))
        draft.pack(anchor="w", fill="x")
        draft.bind("<Configure>", lambda e: draft.configure(wraplength=e.width))
        ttk.Label(box, text="Turn, category and reason: you choose them on the LFM form.",
                  style="Muted.TLabel").pack(anchor="w", pady=(4, 0))

        actions = ttk.Frame(box)
        actions.pack(fill="x", pady=(10, 0))
        hint = ttk.Label(box, text="", style="Muted.TLabel")
        ttk.Button(actions, text="Upload to YouTube", style="Big.TButton",
                   command=lambda: self.upload(video, hint)).pack(side="left")
        ttk.Button(actions, text="Copy description",
                   command=lambda: self.copy(self.description(race, data, server, drivers))).pack(side="left", padx=8)
        ttk.Button(actions, text="Play", command=lambda: os.startfile(video)).pack(side="left")
        ttk.Button(actions, text="Show file", command=lambda: self.show_file(video)).pack(side="left", padx=8)
        hint.pack(anchor="w", pady=(6, 0))

    def show_file(self, video: Path):
        subprocess.Popen(["explorer", "/select,", str(video)])

    def upload(self, video: Path, hint):
        self.copy(video.stem)
        self.show_file(video)
        webbrowser.open(YOUTUBE_UPLOAD)
        hint.configure(text="Drag the selected file into YouTube. The title is copied: paste it. "
                            "Set Visibility to Unlisted, then paste the video link into LFM's form.")

    @staticmethod
    def description(race, data, server, drivers) -> str:
        inc = data["incident"]
        return (f"LFM incident report. {data['race'].get('track', '')}, server {server}, "
                f"{race.started.astimezone():%Y-%m-%d %H:%M}, lap {inc['lap']}, session time "
                f"{make_package.clock(inc.get('session_time_s', 0))}. Drivers: {', '.join(drivers)}.")


def main():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)  # sharp text on scaled screens
    except (AttributeError, OSError):
        pass
    root = tk.Tk()
    try:
        App(root)
    except Exception:
        messagebox.showerror("CrashReport", traceback.format_exc())
        raise
    root.mainloop()


if __name__ == "__main__":
    main()
