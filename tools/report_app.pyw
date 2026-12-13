"""CrashReport desktop tool (D26): one window to make LFM report videos and file them.

Started from the desktop icon (tools/make_shortcut.ps1). Lists the races in the app's race logs; one button
records every race that still needs videos (OBS is started and configured if needed, D27; AC plays the
replay with the report view, D18); then a card per video walks through filing it: upload to YouTube
(assisted, D28), the facts LFM's form asks for, and a "filed" tick. It never picks the opponent, turn,
category or reason, and never submits anything.
"""
import ctypes
import os
import queue
import shutil
import subprocess
import sys
import threading
import time
import tkinter as tk
import traceback
import webbrowser
from datetime import datetime, timezone
from pathlib import Path
from tkinter import font as tkfont
from tkinter import messagebox, ttk

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
import make_package  # noqa: E402
import obs_control  # noqa: E402
import races  # noqa: E402

YOUTUBE_UPLOAD = "https://www.youtube.com/upload"
LFM_MY_RACES = "https://lowfuelmotorsport.com/myaccount/myraces"  # where reports are filed (maintainer)
LFM_AC_GUIDELINE = "https://drive.google.com/file/d/18DJYjeTdA-m0nyrs-yTVDbp9QD4xNTue/view"  # LFM reporting guideline, AC (maintainer)
SECONDS_PER_INCIDENT, SECONDS_PER_RACE = 110, 60
URGENT_HOURS = 12
RED, GREEN, MUTED = "#b00020", "#1b7f3b", "#5f6368"


def local(dt: datetime) -> str:
    return dt.astimezone().strftime("%a %d %b %H:%M")


def hours_left(deadline: datetime) -> float:
    return (deadline - datetime.now(timezone.utc)).total_seconds() / 3600


def left(deadline: datetime) -> str:
    h = hours_left(deadline)
    return "closed" if h <= 0 else f"{h:.0f} h left" if h >= 1 else f"{h * 60:.0f} min left"


def minutes(seconds: float) -> str:
    m = max(1, round(seconds / 60))
    return f"about {m} min"


class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.queue: queue.Queue = queue.Queue()
        self.busy = False
        self.stop_after_race = False
        self.images = []  # keep thumbnails alive
        if not races.SETTINGS.is_file():
            shutil.copyfile(races.SETTINGS.with_name("settings.example.ini"), races.SETTINGS)
        ini = races.read_settings()
        self.out = races.output_dir(ini)
        self.lfm_plus = races.lfm_plus(ini)
        self.max_reports = races.max_reports(ini)
        self.replay_dir = races.documents() / "Assetto Corsa" / "replay" / "temp"
        self.races: list[races.Race] = []
        self.shown: list[races.Race] = []

        root.title("CrashReport")
        try:
            root.iconbitmap(default=str(TOOLS / "crashreport.ico"))
        except tk.TclError:
            pass
        w, h = root.winfo_screenwidth(), root.winfo_screenheight()
        root.geometry(f"{min(w - 80, max(1100, int(w * 0.56)))}x{int(h * 0.88)}+40+30")
        self.styles()
        self.build()
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.bind("<F5>", lambda _: self.refresh())
        root.bind("<FocusIn>", self.on_focus)
        self.last_refresh = 0.0
        self.refresh()
        self.root.after(200, self.poll)

    # --- layout ------------------------------------------------------------------------------------
    def styles(self):
        style = ttk.Style()
        base = tkfont.nametofont("TkDefaultFont")
        base.configure(family="Segoe UI", size=10)
        line = base.metrics("linespace")
        style.configure("Treeview", rowheight=int(line * 1.7))
        style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"))
        style.configure("Title.TLabel", font=("Segoe UI", 18, "bold"))
        style.configure("H2.TLabel", font=("Segoe UI", 11, "bold"))
        style.configure("Big.TButton", font=("Segoe UI", 11, "bold"), padding=(16, 8))
        style.configure("Warn.TLabel", foreground=RED, font=("Segoe UI", 10, "bold"))
        style.configure("Ok.TLabel", foreground=GREEN, font=("Segoe UI", 10, "bold"))
        style.configure("Muted.TLabel", foreground=MUTED)
        style.configure("Step.TLabel", font=("Segoe UI", 10, "bold"))
        style.configure("Card.TLabelframe.Label", font=("Segoe UI", 11, "bold"))
        style.configure("Fact.TLabel", font=("Segoe UI", 10, "bold"))

    def build(self):
        root = self.root
        top = ttk.Frame(root, padding=(16, 12, 16, 4))
        top.pack(fill="x")
        try:
            self.logo = tk.PhotoImage(file=str(TOOLS / "crashreport.png")).subsample(5)
            ttk.Label(top, image=self.logo).pack(side="left", padx=(0, 10))
        except tk.TclError:
            pass
        ttk.Label(top, text="CrashReport", style="Title.TLabel").pack(side="left")
        ttk.Label(top, text="   Report videos for LFM, made from your replays", style="Muted.TLabel").pack(side="left", pady=(8, 0))
        self.status_box = ttk.Frame(top)
        self.status_box.pack(side="right")

        races_box = ttk.LabelFrame(root, text="  Your races  ", padding=10)
        races_box.pack(fill="x", padx=16, pady=6)
        cols = ("race", "server", "videos", "deadline")
        self.tree = ttk.Treeview(races_box, columns=cols, show="headings", height=5, selectmode="browse")
        for col, text, width in zip(cols, ("Race", "Server", "Videos", "Report by"), (520, 110, 190, 260)):
            self.tree.heading(col, text=text, anchor="w")
            self.tree.column(col, width=width, anchor="w")
        self.tree.tag_configure("urgent", foreground=RED)
        self.tree.tag_configure("done", foreground=MUTED)
        self.tree.pack(fill="x")
        self.tree.bind("<<TreeviewSelect>>", lambda _: self.show_videos())

        buttons = ttk.Frame(races_box, padding=(0, 10, 0, 0))
        buttons.pack(fill="x")
        self.make_button = ttk.Button(buttons, text="Make report videos", style="Big.TButton", command=self.make_all)
        self.make_button.pack(side="left")
        self.redo_button = ttk.Button(buttons, text="Make again", command=self.redo)
        self.redo_button.pack(side="left", padx=8)
        self.races_hint = ttk.Label(buttons, text="", style="Muted.TLabel")
        self.races_hint.pack(side="left", padx=8)
        ttk.Button(buttons, text="Refresh", command=self.refresh).pack(side="right")
        ttk.Button(buttons, text="Open videos folder", command=lambda: os.startfile(self.out)).pack(side="right", padx=8)

        self.progress_box = ttk.LabelFrame(root, text="  Recording  ", padding=10)
        self.progress_text = ttk.Label(self.progress_box, text="", style="H2.TLabel")
        self.progress_text.pack(anchor="w")
        self.progress = ttk.Progressbar(self.progress_box, mode="determinate")
        self.progress.pack(fill="x", pady=6)
        row = ttk.Frame(self.progress_box)
        row.pack(fill="x")
        ttk.Label(row, text="Hands off: don't use the mouse or keyboard until this says done. AC and OBS are "
                            "put back as they were at the end.", style="Warn.TLabel").pack(side="left")
        self.stop_button = ttk.Button(row, text="Stop after this race", command=self.ask_stop)
        self.stop_button.pack(side="right")

        self.videos_box = ttk.LabelFrame(root, text="  Videos  ", padding=10)
        self.videos_box.pack(fill="both", expand=True, padx=16, pady=(6, 16))
        canvas = tk.Canvas(self.videos_box, highlightthickness=0, background=ttk.Style().lookup("TFrame", "background"))
        scroll = ttk.Scrollbar(self.videos_box, orient="vertical", command=canvas.yview)
        self.cards = ttk.Frame(canvas)
        self.cards.bind("<Configure>", lambda _: canvas.configure(scrollregion=canvas.bbox("all")))
        window = canvas.create_window((0, 0), window=self.cards, anchor="nw")
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(window, width=e.width))
        canvas.bind_all("<MouseWheel>", lambda e: canvas.yview_scroll(int(-e.delta / 120), "units"))
        canvas.configure(yscrollcommand=scroll.set)
        canvas.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.canvas = canvas

    # --- status ------------------------------------------------------------------------------------
    def check_status(self):
        for child in self.status_box.winfo_children():
            child.destroy()
        items = []
        if races.find_ac_dir() is None:
            items.append(("Assetto Corsa not found", None, None))
        elif not races.running("steam.exe"):
            items.append(("Steam is not running", "Start Steam", lambda: os.startfile("steam://open/main")))
        if obs_control.obs_exe() is None:
            items.append(("OBS Studio is not installed", "Get OBS", lambda: webbrowser.open("https://obsproject.com")))
        if not items:
            ttk.Label(self.status_box, text="✓ Ready", style="Ok.TLabel").pack(side="right")
            return
        for text, button, action in items:
            ttk.Label(self.status_box, text=text, style="Warn.TLabel").pack(side="left", padx=(12, 4))
            if button:
                ttk.Button(self.status_box, text=button, command=lambda a=action: (a(), self.root.after(8000, self.check_status))).pack(side="left")

    def on_focus(self, event):
        """Coming back to the window (after a race, say): show new races. Only when the list changed, so
        a link being typed on a card is never thrown away."""
        if self.busy or time.time() - self.last_refresh < 15 or event.widget.winfo_toplevel() is not self.root:
            return
        self.last_refresh = time.time()
        now = [(r.log, r.state) for r in races.list_races(self.out, self.replay_dir, self.lfm_plus)]
        if now != [(r.log, r.state) for r in self.races]:
            self.refresh()

    # --- races -------------------------------------------------------------------------------------
    def refresh(self):
        self.last_refresh = time.time()
        selected = self.selected()
        keep = selected.log if selected else None
        self.races = races.list_races(self.out, self.replay_dir, self.lfm_plus)
        # Races LFM no longer takes reports for are left out unless they have videos.
        self.shown = [r for r in self.races if r.state != "window closed" or races.videos_of(self.out, r)]
        self.tree.delete(*self.tree.get_children())
        for i, r in enumerate(self.shown):
            videos = races.videos_of(self.out, r)
            filed = sum(1 for v in videos if v.get("filed"))
            if r.state == "new":
                state = f"{len(r.incidents)} to make"
            elif videos:
                state = f"{filed} of {len(videos)} filed" if filed else f"{len(videos)} ready to file"
            else:
                state = {"no incidents": "no incidents", "no replay": "replay missing"}.get(r.state, r.state)
            tags = ()
            if videos and filed == len(videos) or r.state == "no incidents":
                tags = ("done",)
            elif hours_left(r.deadline) < URGENT_HOURS:
                tags = ("urgent",)
            self.tree.insert("", "end", iid=str(i), tags=tags, values=(
                r.title, r.server, state, f"{local(r.deadline)}   ({left(r.deadline)})"))
        todo = self.todo()
        n = sum(len(r.incidents) for r in todo)
        seconds = n * SECONDS_PER_INCIDENT + len(todo) * SECONDS_PER_RACE
        self.make_button.configure(
            text=f"Make report videos  ({n} incident{'s' * (n != 1)}, {minutes(seconds)})" if n else "No new incidents",
            state="normal" if n and not self.busy else "disabled")
        self.redo_button.configure(state="disabled" if self.busy else "normal")
        self.races_hint.configure(text="" if self.shown else "No races yet: race on LFM with the CrashReport app on, "
                                                             "then come back here.")
        index = next((i for i, r in enumerate(self.shown) if r.log == keep), None)
        if index is None and self.shown:
            index = next((i for i, r in enumerate(self.shown) if r.state in ("new", "videos ready")), 0)
        if index is not None:
            self.tree.selection_set(str(index))
        self.show_videos()
        self.check_status()

    def todo(self) -> list:
        return [r for r in self.shown if r.state == "new"]

    def selected(self):
        sel = self.tree.selection()
        return self.shown[int(sel[0])] if sel and int(sel[0]) < len(self.shown) else None

    # --- recording ---------------------------------------------------------------------------------
    def make_all(self):
        self.start(self.todo())

    def redo(self):
        race = self.selected()
        if race is None:
            return
        if race.state == "window closed":
            messagebox.showinfo("CrashReport", "LFM no longer takes reports for this race.")
            return
        if race.replay is None:
            messagebox.showinfo("CrashReport", "AC's autosaved replay of this race is missing, so it can't be "
                                               "recorded. Is replay autosave on (Content Manager > Settings > "
                                               "Assetto Corsa > Miscellaneous)?")
            return
        race.incidents_file, race.incidents = races.load_incidents(self.out, race.log)
        if not race.incidents:
            messagebox.showinfo("CrashReport", "No car-to-car incidents of yours in this race.")
            return
        if races.videos_of(self.out, race) and not messagebox.askyesno(
                "CrashReport", "Record this race's videos again? The current videos are replaced."):
            return
        self.start([race])

    def start(self, todo: list):
        if not todo or self.busy:
            return
        if not races.running("steam.exe"):
            if messagebox.askyesno("CrashReport", "Assetto Corsa needs Steam to play the replay. Start Steam now?"):
                os.startfile("steam://open/main")
                messagebox.showinfo("CrashReport", "Press Make report videos again once Steam has started.")
            return
        if races.running("acs.exe"):
            messagebox.showwarning("CrashReport", "Assetto Corsa is open. Close it, then press the button again.")
            return
        self.busy, self.stop_after_race = True, False
        self.make_button.configure(state="disabled")
        self.redo_button.configure(state="disabled")
        self.stop_button.configure(state="normal", text="Stop after this race")
        self.stop_button.pack(side="right") if len(todo) > 1 else self.stop_button.pack_forget()
        self.total_steps = sum(r.steps for r in todo)
        self.total_seconds = sum(len(r.incidents) for r in todo) * SECONDS_PER_INCIDENT + len(todo) * SECONDS_PER_RACE
        self.started_at = time.time()
        self.progress["maximum"] = self.total_steps
        self.progress["value"] = 0
        self.progress_text.configure(text="Getting ready")
        self.progress_box.pack(fill="x", padx=16, pady=6, after=self.tree.master)
        threading.Thread(target=self.work, args=(todo,), daemon=True).start()

    def ask_stop(self):
        self.stop_after_race = True
        self.stop_button.configure(state="disabled", text="Stopping after this race")

    def work(self, todo: list):
        """Background thread: OBS, then one AC launch per race. Talks to the window only through the queue."""
        started_obs, results, errors = None, [], []
        ac_dir = races.find_ac_dir()
        try:
            if races.running("obs64.exe"):
                port, _ = obs_control.prepare_websocket(races.SETTINGS, obs_running=True)
                if not obs_control.port_open(port):
                    raise RuntimeError("OBS is open but doesn't answer CrashReport. Close OBS and press the button "
                                       "again: CrashReport starts it the right way itself.")
            else:
                self.queue.put(("progress", 0, "Starting OBS"))
                started_obs = obs_control.start(races.SETTINGS)
            base = 0
            for n, race in enumerate(todo, start=1):
                if self.stop_after_race:
                    break
                prefix = f"Race {n} of {len(todo)}, " if len(todo) > 1 else ""

                def report(done, text, base=base, prefix=prefix):
                    self.queue.put(("progress", base + done, prefix + text[:1].upper() + text[1:]))
                try:
                    results += races.record_race(race, self.out, ac_dir, self.lfm_plus, report)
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
                    text = msg[2]
                    if msg[1]:
                        elapsed = time.time() - self.started_at
                        fraction = msg[1] / max(1, self.total_steps)
                        remaining = max(elapsed / fraction * (1 - fraction), 20) if fraction > 0.15 else \
                            max(self.total_seconds - elapsed, 30)
                        text += f"   ({minutes(remaining)} left)"
                    self.progress_text.configure(text=text)
                elif msg[0] == "done":
                    self.finished(msg[1], msg[2])
        except queue.Empty:
            pass
        self.root.after(200, self.poll)

    def finished(self, results, errors):
        self.busy = False
        self.progress_box.pack_forget()
        self.refresh()
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()
        self.root.bell()
        bad = [f"{v.name}: {', '.join(p)}" for v, p, _ in results if p]
        if errors or bad:
            messagebox.showerror("CrashReport", "Something went wrong:\n\n" + "\n\n".join(errors + bad))
        elif results:
            messagebox.showinfo("CrashReport", f"Done: {len(results)} video{'s' * (len(results) != 1)} ready. "
                                               "Upload each one and file it on LFM (the steps are on its card).")

    def close(self):
        if self.busy:
            messagebox.showwarning("CrashReport", "Still recording. Wait until it says done: AC and OBS are put "
                                                  "back as they were at the end.")
            return
        self.root.destroy()

    # --- video cards -------------------------------------------------------------------------------
    def show_videos(self):
        for child in self.cards.winfo_children():
            child.destroy()
        self.images.clear()
        self.canvas.yview_moveto(0)
        race = self.selected()
        if race is None:
            self.note("No races yet. Race on LFM with the CrashReport app on in AC (it writes a log of each race), "
                      "then come back here.")
            return
        videos = races.videos_of(self.out, race)
        if not videos:
            self.note({"new": "No videos yet: press Make report videos.",
                       "no incidents": "No car-to-car incidents of yours in this race: nothing to report.",
                       "no replay": "AC's autosaved replay of this race is missing, so it can't be recorded. "
                                    "Turn on replay autosave for next time (Content Manager > Settings > "
                                    "Assetto Corsa > Miscellaneous).",
                       "window closed": "LFM no longer takes reports for this race."}.get(race.state, ""))
            return
        self.disclaimer()
        if len(videos) > self.max_reports:
            self.note(f"LFM takes {self.max_reports} reports per race and this race has {len(videos)} incidents: "
                      "file the ones that matter most.", warn=True)
        for n, data in enumerate(videos, start=1):
            self.card(race, data, n, len(videos))

    def disclaimer(self):
        """The one reminder the maintainer asked for: the user, not the tool, answers for the video."""
        box = ttk.Frame(self.cards, padding=(10, 8), relief="solid", borderwidth=1)
        box.pack(fill="x", pady=(0, 12))
        ttk.Button(box, text="Open the reporting guideline",
                   command=lambda: webbrowser.open(LFM_AC_GUIDELINE)).pack(side="right", anchor="n", padx=(12, 0))
        label = ttk.Label(box, text="Always watch each video yourself and make sure it meets LFM's reporting guideline "
                                    "before you submit a report. CrashReport makes the video; the report is yours.",
                          style="Warn.TLabel")
        label.pack(side="left", fill="x", expand=True)
        label.bind("<Configure>", lambda e: label.configure(wraplength=e.width))

    def note(self, text: str, warn: bool = False):
        label = ttk.Label(self.cards, text=text, style="Warn.TLabel" if warn else "Muted.TLabel")
        label.pack(anchor="w", fill="x", pady=(0, 8))
        label.bind("<Configure>", lambda e: label.configure(wraplength=e.width))

    def copy_button(self, parent, text: str, value, width: int = 8):
        """A button that copies value() (or value) and says so for a moment."""
        def do():
            v = value() if callable(value) else value
            if not v:
                return
            self.root.clipboard_clear()
            self.root.clipboard_append(v)
            button.configure(text="Copied ✓")
            self.root.after(1500, lambda: button.winfo_exists() and button.configure(text=text))
        button = ttk.Button(parent, text=text, width=width, command=do)
        return button

    def card(self, race, data, n, total):
        video = Path(data["video"]["file"])
        inc = data["incident"]
        server = data["race"].get("server_id") or race.server
        deadline = race.deadline  # from settings.ini's lfm_plus, the same as the race list
        drivers = [make_package.display(d["name"]) for d in inc["drivers"]]
        title = f"Incident {n} of {total}:  lap {inc['lap']},  {drivers[0]} vs {drivers[1]}"
        if len(drivers) > 2:
            title += f"  (+{len(drivers) - 2} more)"
        box = ttk.LabelFrame(self.cards, text=f"  {title}  ", padding=12, style="Card.TLabelframe")
        box.pack(fill="x", pady=(0, 12))
        box.columnconfigure(2, weight=1)

        shot = races.thumbnail(self.out, data)
        if shot:
            try:
                image = tk.PhotoImage(file=str(shot)).subsample(3)
                self.images.append(image)
                left_col = ttk.Frame(box)
                left_col.grid(row=0, column=0, rowspan=4, sticky="nw", padx=(0, 16))
                ttk.Button(left_col, image=image, command=lambda: os.startfile(video)).pack()
                ttk.Label(left_col, text="click to play", style="Muted.TLabel").pack()
            except tk.TclError:
                pass

        def wrapping(parent, text, style="Muted.TLabel"):
            label = ttk.Label(parent, text=text, style=style)
            label.bind("<Configure>", lambda e: label.configure(wraplength=max(200, e.width)))
            return label

        def step(row, number, text):
            ttk.Label(box, text=f"{number}  {text}", style="Step.TLabel").grid(row=row, column=1, sticky="nw",
                                                                                padx=(0, 14), pady=(10, 0))

        # File
        head = ttk.Frame(box)
        head.grid(row=0, column=1, columnspan=2, sticky="ew")
        ttk.Label(head, text=video.name, style="Muted.TLabel").pack(side="left")
        ttk.Button(head, text="Play", command=lambda: os.startfile(video)).pack(side="right")
        ttk.Button(head, text="Show file", command=lambda: self.show_file(video)).pack(side="right", padx=6)

        # 1. Upload
        step(1, "1.", "Upload")
        up = ttk.Frame(box)
        up.grid(row=1, column=2, sticky="ew", pady=(10, 0))
        buttons = ttk.Frame(up)
        buttons.grid(row=0, column=0, columnspan=3, sticky="w")
        ttk.Button(buttons, text="Upload to YouTube", command=lambda: self.upload(video, hint)).pack(side="left")
        self.copy_button(buttons, "Copy description", lambda: self.description(race, data, server, drivers), 16).pack(
            side="left", padx=6)
        hint = wrapping(up, "Opens YouTube's upload page and shows the video to drag in; the title is copied. "
                            "Set Visibility to Unlisted, then paste the video's link here:")
        hint.grid(row=1, column=0, columnspan=3, sticky="ew", pady=(6, 2))
        url = tk.StringVar(value=data["video"].get("youtube_url", ""))
        entry = ttk.Entry(up, textvariable=url, width=48)
        entry.grid(row=2, column=0, columnspan=2, sticky="w")
        link_state = ttk.Label(up, text="")
        link_state.grid(row=2, column=2, sticky="w", padx=8)
        up.columnconfigure(2, weight=1)
        wrapping(up, "No YouTube? If LFM's form offers Upload Report Video (Patreon, up to 3 min), you can drag "
                     "the file in there instead.").grid(row=3, column=0, columnspan=3, sticky="ew", pady=(4, 0))

        def link_changed(*_):
            value = url.get().strip()
            ok = value.startswith(("http://", "https://"))
            link_state.configure(text="✓ saved" if ok else "" if not value else "that's not a link",
                                 style="Ok.TLabel" if ok else "Warn.TLabel")
            if (data["video"].get("youtube_url") or "") != value and (ok or not value):
                data["video"]["youtube_url"] = value
                races.save_report(data)
        url.trace_add("write", link_changed)
        link_changed()

        # 2. LFM's form, in the form's order (docs/LFM_REPORT_FORM.md)
        step(2, "2.", "Report")
        form = ttk.Frame(box)
        form.grid(row=2, column=2, sticky="ew", pady=(10, 0))
        top = ttk.Frame(form)
        top.grid(row=0, column=0, columnspan=3, sticky="ew", pady=(0, 4))
        ttk.Button(top, text="Open My Races", command=lambda: webbrowser.open(LFM_MY_RACES)).pack(side="left", anchor="n")
        wrapping(top, f"on LFM, find the {local(race.started)} race (server {server}) and report the incident. "
                      "Fill in (buttons copy):").pack(side="left", fill="x", expand=True, padx=(8, 0))
        message = None
        rows = [("Lap", str(inc["lap"])),
                ("Turn", None),
                ("Report Opponent", None),
                ("Category, Reason", None),
                ("Video link", url.get),
                ("Message", data.get("comment_draft", "")),
                ("Confirmation", None)]
        for r, (label, value) in enumerate(rows, start=1):
            ttk.Label(form, text=label, style="Muted.TLabel").grid(row=r, column=0, sticky="nw", pady=3, padx=(0, 14))
            if label == "Report Opponent":
                names = ttk.Frame(form)
                names.grid(row=r, column=1, columnspan=2, sticky="w", pady=1)
                for i, name in enumerate(drivers[1:]):
                    self.copy_button(names, name, name, 0).grid(row=i // 3, column=i % 3, sticky="w", padx=(0, 6), pady=1)
                ttk.Label(names, text="pick one", style="Muted.TLabel").grid(row=0, column=3, sticky="w", padx=4)
                continue
            if value is None:
                text = {"Turn": "you choose: the corner number on LFM's track map",
                        "Category, Reason": "you choose",
                        "Confirmation": "tick it, then Submit"}[label]
                ttk.Label(form, text=text, style="Muted.TLabel").grid(row=r, column=1, sticky="w", pady=3)
                continue
            shown = ttk.Label(form, style="Fact.TLabel" if label != "Message" else "TLabel")
            shown.grid(row=r, column=1, sticky="ew", pady=3)
            if callable(value):
                def show_link(*_, s=shown):
                    s.configure(text=url.get().strip() or "paste the link in step 1 first",
                                style="Fact.TLabel" if url.get().strip() else "Muted.TLabel")
                url.trace_add("write", show_link)
                show_link()
            else:
                shown.configure(text=value)
            if label == "Message":
                message = shown
            self.copy_button(form, "Copy", value).grid(row=r, column=2, sticky="ne", padx=(8, 0), pady=1)
        form.columnconfigure(1, weight=1)

        def wrap_message(_=None):
            cell = form.grid_bbox(1, 6)
            if message is not None and cell[2] > 50:
                message.configure(wraplength=cell[2])
        form.bind("<Configure>", wrap_message)

        # 3. Done
        step(3, "3.", "Done")
        filed = tk.BooleanVar(value=bool(data.get("filed")))

        def filed_changed():
            data["filed"] = filed.get()
            races.save_report(data)
            self.refresh_row(race)
        ttk.Checkbutton(box, text=f"Filed on LFM   (report by {local(deadline)}, {left(deadline)})", variable=filed,
                        command=filed_changed).grid(row=3, column=2, sticky="w", pady=(10, 0))

    def refresh_row(self, race):
        """Update the race's Videos column after a card changed, without rebuilding the cards."""
        i = self.shown.index(race)
        videos = races.videos_of(self.out, race)
        filed = sum(1 for v in videos if v.get("filed"))
        values = list(self.tree.item(str(i), "values"))
        values[2] = f"{filed} of {len(videos)} filed" if filed else f"{len(videos)} ready to file"
        self.tree.item(str(i), values=values, tags=("done",) if filed == len(videos) else ())

    def show_file(self, video: Path):
        subprocess.Popen(["explorer", "/select,", str(video)])

    def upload(self, video: Path, hint):
        self.root.clipboard_clear()
        self.root.clipboard_append(video.stem)
        self.show_file(video)
        webbrowser.open(YOUTUBE_UPLOAD)
        hint.configure(text="YouTube is opening in your browser. Drag the selected file into it, paste the title "
                            "(Ctrl+V, it's copied), set Visibility to Unlisted, then paste the video's link here:",
                       style="Step.TLabel")

    @staticmethod
    def description(race, data, server, drivers) -> str:
        inc = data["incident"]
        return (f"LFM incident report. {data['race'].get('track', '')}, server {server}, "
                f"{race.started.astimezone():%Y-%m-%d %H:%M}, lap {inc['lap']}, session time "
                f"{make_package.clock(inc.get('session_time_s', 0))}. Drivers: {', '.join(drivers)}.")


def main():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)  # sharp text on scaled screens
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("CrashReport")  # own taskbar icon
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
