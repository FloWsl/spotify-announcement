' Launch the announcer with NO console window (pythonw), for autostart-on-login.
' Self-locating: uses this .vbs file's own folder, so no hardcoded paths.
Set fso = CreateObject("Scripting.FileSystemObject")
Set sh  = CreateObject("WScript.Shell")
folder  = fso.GetParentFolderName(WScript.ScriptFullName)
sh.CurrentDirectory = folder
sh.Run """" & folder & "\.venv\Scripts\pythonw.exe"" """ & folder & "\spotify_announce.py""", 0, False
