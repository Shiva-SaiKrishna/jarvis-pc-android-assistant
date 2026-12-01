@echo off
echo ===================================================
echo        CREATING JARVIS DESKTOP SHORTCUT
echo ===================================================
echo.

powershell -Command "$d = [System.Environment]::GetFolderPath('Desktop'); $s = (New-Object -COM WScript.Shell).CreateShortcut(\"$d\JARVIS.lnk\"); $s.TargetPath = '%~dp0run_app.bat'; $s.WorkingDirectory = '%~dp0'; $s.IconLocation = 'imageres.dll,203'; $s.Save()"

echo [SUCCESS] JARVIS shortcut created on your Desktop!
echo You can now open JARVIS by simply double-clicking the "JARVIS" icon on your Desktop.
echo.
pause
