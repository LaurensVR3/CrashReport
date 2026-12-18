# Manual tests

Claude Code can run AC offline itself with `tools/ac_offline.ps1` (D15): offline parts of a test (MT0, the AI part of MT2) it runs and checks on its own. Anything online, anything that needs someone driving, and anything that needs judging by eye stays with the maintainer: ask them to run it and paste back the listed evidence.

## MT1: Preflight
1. Disable the pedal HUD app, start a session, open CrashReport.
2. Expect: preflight lists the missing app and refuses to record.
3. Enable it, turn off Names over cars, repeat. Expect: that is listed.
**Paste back:** screenshot of the preflight result.

## MT0: Recorder writes a log (spike S5)
1. Make sure the app symlink exists on the PC you drive on (`docs/DEV_SANDBOX.md` step 8).
2. In CM, start an offline Practice session, any car and track. Do not open the CrashReport window. Drive about one minute, then quit to CM.
3. Start a second offline Practice session. Open the CrashReport window (app bar on the right side of the screen). Note the status line. Drive about one minute, then quit.
4. Look in `Documents\CrashReport\logs` on that PC (the folder settings.ini's `output_dir` names, if it names one). There should be two `.jsonl` files. On the sim rig, copy them to `Z:\CrashReport-recordings\`.
5. Run `python tools/log_summary.py <file>` on each (or tell Claude Code where they are on Z:).
**Paste back:** the folder listing with file sizes, the status line text from step 3 (or a screenshot), and both summaries. If there is no file, paste the status line and `Documents\Assetto Corsa\logs\custom_shaders_patch.log` lines that mention CrashReport.

## MT2: Contact logging (spike S2)
1. Offline Race with at least 3 AI cars. During the race cause, and note the lap and rough time of: one car-to-car contact, one wall contact, one light tap. Finish or quit.
2. Run `python tools/log_summary.py <file>` on the newest log.
3. Then one real LFM race (or practice) with other drivers. Note any contacts you have or see, with lap and rough time.
4. Run the summary on that log too.
**Paste back:** both summaries and your list of contacts. Do the logged contacts match what you saw? Are other drivers' contacts in the online log (`remote True`)?

## MT3: Replay control (spike S1)
Claude Code runs this itself with `tools/ac_offline.ps1 -Replay` (spike S1 passed). What stays manual is judging by eye:
1. Run the replay command from `docs/HANDOFF.md` (with `-Incidents`) and do not use the PC while it runs (AC must stay in front).
2. Watch the four views.
**Paste back:** yes/no for each: steering wheel visible and not locked in both cockpit views; names over cars visible; pedals, HUD and standings app visible and legible.

## MT4: Recording (spike S3)
Claude Code runs the capture itself (`[OBS] record = true`, replay command in `docs/HANDOFF.md`); the video lands in `Documents\CrashReport\videos\`.
1. Watch the newest video.
**Paste back:** yes/no: sound plays and sounds right (the replay is stepped per frame), pedal HUD, HUD, Realtime app (selected car highlighted; A20) and driver names visible and legible throughout; wheel visible and not locked in every cockpit view; anything that looks wrong. Also: is your own OBS setup (scenes, canvas) as you left it?
**Result (2026-12-13, maintainer, T1 crash video):** pass: "the video is good", audio good. Shared with fellow stewards for feedback.

## MT5: Package
Claude Code builds it (`tools/make_package.py`, see `docs/HANDOFF.md`); the first one is the T1 crash video in `Documents\CrashReport\2026-12-12_vhe_interlagos_race\` on the sim rig (moved from `C:\Development\CrashReport` 2026-12-14).
1. File the report (or open the form) for that race with the video and the lines `make_package.py` printed.
**Paste back:** is the file name right as an upload title (server number as LFM shows it?), is the lap number the one LFM's form expects (A19), and do the names match the opponent dropdown exactly.

**Result (2026-12-13): PASS.** The maintainer filed the T1 report with the desktop tool: lap 1 correct, server 346028-1 correct, driver names match LFM's dropdown.

## MT7: Desktop tool
After one or more LFM races on the rig: run `git pull` (or this branch) and once `powershell -ExecutionPolicy Bypass -File tools\setup.ps1` (it installs pywebview), then double-click the CrashReport icon on the desktop (OBS may be open or closed). The setup wizard opens the first time: see MT8.
1. Press "Make report videos" in the red strip and leave the PC alone until the progress ring says done. Try closing the window while it records: it must refuse and say why.
2. On a video card, follow steps 1 to 3: "Upload to YouTube", upload, copy the video's link on YouTube and switch back to CrashReport: the link must fill in by itself ("Pasted from your clipboard and saved"). Fill LFM's form with the Copy buttons and the driver chips, then turn on "I submitted this report on LFM": the card folds and the race's badge counts it.
3. Close and reopen the tool: the link and the switch are still there.
3a. On another card, press "It was my fault" or "Racing incident" under step 3 (D33): the card folds with "Not reporting: ..." and the race's badge counts it as done. Press it again on the unfolded card: it is open again.
3b. Watch the top view at the end of a video: each car shows once, with no ghost beside it, and its name moves with it without jumping (issue #2, A27, D34).
4. Switch Windows to dark mode (Settings > Personalization > Colors > app mode) and reopen: the window and its title bar are dark (A24).
**Paste back:** what was unclear or slow, anything you had to type or look up that the tool could have given you, whether lap (A19) and server (A21) matched LFM, whether the names match LFM's dropdown, and a screenshot of a card.

## MT8: Setup wizard
On a PC where something is missing (the rig, after turning replay autosave off in Content Manager; or a fresh PC): open CrashReport. The first time it shows the setup wizard (afterwards: Settings > Setup).
1. Step 2 "Check your PC": every row matches the PC. Press "Fix it" on Replay autosave with AC closed: the row turns green, and `Documents\Assetto Corsa\cfg\replay.ini.crashreport-setup-backup` holds the old file. Open Content Manager > Settings > Assetto Corsa > Miscellaneous: autosave is on and the size shows 2000 MB (A22).
2. Step 3: pick LFM or LFM+; `app\CrashReport\settings.ini` gets `lfm_plus` and `max_reports` to match, and the races' "h left" changes accordingly.
3. Finish: reopening the tool no longer shows the wizard.
**Paste back:** the check rows as shown (a screenshot), what Content Manager shows for the replay settings, and anything in the wizard that was unclear.

## MT9: CrashReport.exe install, update, uninstall
On the rig, with AC closed. The rig's AC app folder is a symlink to the repo, which the exe leaves alone; to test the real install, delete that link first (only the link goes; the repo keeps the files) and after step 4 run `powershell -ExecutionPolicy Bypass -File tools\setup.ps1` to link it again.
1. Download `CrashReport.exe` from the GitHub release (or the workflow artifact) and double-click it in Downloads. SmartScreen: More info > Run anyway. The window opens with the setup wizard. There is a CrashReport icon on the desktop and in the Start menu, and CrashReport is in Settings > Apps > Installed apps. `<AC>\apps\lua\CrashReport` holds the app with a `settings.ini`.
2. Finish the wizard (LFM or LFM+), then race offline or online once: a race log appears and the race shows in the window.
3. Update: run the same or a newer `CrashReport.exe` from Downloads again. It opens normally, and `settings.ini` still has your choices.
4. Uninstall (D36), with AC and OBS closed, from Settings > Data > Uninstall... (or Installed apps). It asks first, then whether to delete your race logs and videos (with their size): answer No. Afterwards these are gone: the icons, the Installed apps entry, `%LOCALAPPDATA%\Programs\CrashReport`, `%LOCALAPPDATA%\CrashReport`, the in-game app, `%APPDATA%\obs-studio\basic\profiles\CrashReport`, `%APPDATA%\obs-studio\basic\scenes\CrashReport.json`, `%APPDATA%\obs-studio\plugin_config\obs-websocket\config.json.crashreport-backup` (config.json is back as it was before CrashReport), `Documents\Assetto Corsa\cfg\*.crashreport*`, and the `AC_*.acreplay` copies straight in `Documents\Assetto Corsa\replay` (not in `temp`). `Documents\CrashReport` is still there. No `crashreport-uninstall.log` in `%TEMP%`. OBS starts with your own profile and scenes (A28).
5. Install again, record once, uninstall and answer Yes: `Documents\CrashReport` is gone too.
**Paste back:** what SmartScreen and your antivirus showed (A25), anything unclear, a screenshot of the first window, and `dir` of the folders in step 4 after uninstalling.

## MT6: Rules acceptance
Compare the first real package against LFM's example report video. List any rule from `docs/LFM_RULES.md` that is not met.

## MT10: Settings and keeping data (D35)
On the rig with real races in `Documents\CrashReport`. Open CrashReport: if anything was past the keep times, a message says what was cleaned up.
1. Settings (top right) opens on Setup: the same checks and LFM account as the wizard. "Show the welcome guide again" opens the wizard.
2. Data: the space used matches Explorer's size of `Documents\CrashReport` (roughly), and the folder is right. Open shows it.
3. Set Videos to 1 week: if older videos exist it first says how many and how much, and "Keep them" changes nothing. Confirm: the videos are gone, their cards say "Video deleted", races still within their report window kept theirs.
4. Turn on "Delete a video once its report is done": it offers to delete the videos of cards already done; choose "Delete them too" and find them in the Recycle Bin. Mark another card Filed: the message offers Open Recycle Bin, and the card says "Filed · video deleted".
5. Change... the folder to another drive, with AC closed: it warns first that the old races stay. Race once: the new log is in the new folder. Use default goes back (the old races show again).
6. Record a race ("Make report videos"): afterwards `Documents\Assetto Corsa\replay` holds no new `AC_*.acreplay` copy (only `temp` has it).
**Paste back:** screenshots of the Data tab before and after step 3, anything that surprised you or was unclear, and `dir "Documents\Assetto Corsa\replay"` after step 6.

## MT11: Only AC's own apps in the videos, restarted race (D37, D38)
On the rig, with MyHud (or any other overlay app) and Python apps such as SimHub or Real Penalty switched on as usual.
1. Start an offline race, restart it once after a lap, crash a few times in the restarted race, and finish.
2. CrashReport: the race (start time of the restart) shows its incidents. Make report videos.
3. Each video shows the restarted race (not the first start), with only Realtime top left, Essentials top centre, Pedals bottom right and the name tags: no MyHud, no other app.
4. Start AC normally afterwards: MyHud and your Python apps are back where they were.
5. With OBS open and streaming (or recording), Make report videos: AC stops after the first incident and the window says OBS is streaming; your stream kept going unchanged.
**Paste back:** a frame of one video, a screenshot of AC with MyHud back (step 4), and the message of step 5.

## MT12: Restore my Assetto Corsa settings (D39)
1. Make report videos, and while AC plays the first incident close AC with Alt+F4 and end CrashReport's PowerShell with Task Manager (or pull the plug on the run another way).
2. Start AC normally: it may come up in the report layout (1920x1080 window, your apps missing). Close it.
3. Open CrashReport: it offers "Put your Assetto Corsa settings back?". Choose Restore my settings.
4. Start AC: your own layout and apps are back. In Settings > Setup, Restore now says there was nothing to restore.
**Paste back:** what you saw at step 2 and 3, and whether OBS was left on the CrashReport profile.

## MT13: Stream or record in your own OBS while CrashReport records (S8, D40)
1. In your own OBS, start a recording (or a stream) that captures Assetto Corsa or your desktop.
2. CrashReport: Make report videos for a race with an incident.
3. Your OBS keeps recording the whole time; its profile and scenes stay yours. CrashReport's video is complete and smooth.
4. Stop your recording and play it: no gaps or stutter while CrashReport worked.
**Paste back:** whether both videos are fine, and any stutter or dropped frames OBS reported (Stats dock).

## MT14: Stop a recording halfway, then the next race (D42)
1. Have at least two races with incidents to record. In your own OBS, start a stream or recording.
2. CrashReport: Make report videos. While the first race records, close Assetto Corsa yourself (Alt+F4).
3. The second race starts by itself and records normally. No OBS window and no "OBS is still currently active" question appear at any time.
4. At the end the dialog lists only the first race as failed. Your own OBS kept streaming or recording.
**Paste back:** the done dialog's text, and whether any OBS window or question showed.

**Result (2026-12-18): PASS.** Maintainer, test build of v0.0.6 on the rig: "seems good on all counts".

## MT15: Record per race, leave incidents out, record one again (D43)
1. Pick a race with two or more incidents that has no videos yet. Its page lists them under "N incidents to record". The left list shows `<track> - <race id>` (e.g. `Circuit Zolder - 346090`).
2. On one incident press Racing incident. It moves to "Not reporting" and the counts (page, left list, top bar) go down by one.
3. Press Record this race. Only that race's remaining incidents are recorded (the progress says "incident 1 of N-1").
4. On one of the new videos, press Record again and confirm. Only that incident is played; its card comes back with a new video and an empty link; the race's other cards keep their links and ticks.
5. Under Not reporting, press Record it after all: the incident is back on the list to record.
**Paste back:** what you saw at steps 2 to 5, and anything that looked wrong.

**Result (2026-12-18): PASS.** Maintainer, test build of v0.0.6 on the rig: "seems good on all counts".
