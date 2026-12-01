@echo off
:: Self-elevation script to run as admin
:init
setlocal DisableDelayedExpansion
set "batchPath=%~0"
for %%i in (%0) do set "batchName=%%~ni"
set "vbsGetPrivileges=%temp%\OEgetPriv_%batchName%.vbs"
setlocal EnableDelayedExpansion

:checkPrivileges
NET FILE 1>NUL 2>NUL
if '%errorlevel%' == '0' ( goto gotPrivileges ) else ( goto getPrivileges )

:getPrivileges
if '%1'=='ELEV' (shift & goto gotPrivileges)
echo Set UAC = CreateObject^("Shell.Application"^) > "%vbsGetPrivileges%"
echo args = "ELEV" >> "%vbsGetPrivileges%"
echo For Each strArg in WScript.Arguments >> "%vbsGetPrivileges%"
echo args = args ^& " " ^& strArg >> "%vbsGetPrivileges%"
echo Next >> "%vbsGetPrivileges%"
echo UAC.ShellExecute "!batchPath!", args, "", "runas", 1 >> "%vbsGetPrivileges%"
WScript.ShellExecute = ""
exit /B

:gotPrivileges
if exist "%vbsGetPrivileges%" ( del "%vbsGetPrivileges%" )

:: Add run.bat to startup folder
echo [INFO] Copying shortcut to Windows Startup folder...
powershell "$s=(New-Object -COM WScript.Shell).CreateShortcut('%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\Jarvis.lnk');$s.TargetPath='%~dp0run_app.bat';$s.WorkingDirectory='%~dp0';$s.Save()"
echo [SUCCESS] JARVIS registered for startup boots!
pause
