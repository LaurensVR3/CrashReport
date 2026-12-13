@echo off
rem After a race: make the LFM report videos for your incidents (tools\make_videos.ps1).
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\make_videos.ps1" %*
pause
