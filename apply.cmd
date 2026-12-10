@echo off
setlocal
set "SOURCE=%~dp0plugin\zoo-theme"
set "SKILLS=%USERPROFILE%\.claude\skills"
if defined CLAUDE_CONFIG_DIR set "SKILLS=%CLAUDE_CONFIG_DIR%\skills"
set "TARGET=%SKILLS%\zoo-theme"
if not exist "%SOURCE%\hooks\scenes.js" goto missing
robocopy "%SOURCE%" "%TARGET%" /MIR /R:2 /W:2 /NFL /NDL /NJH /NJS /NP
if errorlevel 8 goto failed
echo Installed the zoo theme in %TARGET%. Start a new session in the Code tab of the Claude desktop app.
exit /b 0

:missing
echo apply.cmd: plugin/zoo-theme/hooks/scenes.js is missing: run python3 -B theme.py first 1>&2
exit /b 1

:failed
echo apply.cmd: robocopy could not copy the theme to %TARGET% 1>&2
exit /b 1
