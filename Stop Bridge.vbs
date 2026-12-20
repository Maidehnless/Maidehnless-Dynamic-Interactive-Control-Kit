Option Explicit
Dim fso, sh, base, exe, result
Set fso = CreateObject("Scripting.FileSystemObject")
Set sh = CreateObject("WScript.Shell")
base = fso.GetParentFolderName(WScript.ScriptFullName)
exe = base & "\.venv\Scripts\pythonw.exe"
If Not fso.FileExists(exe) Then WScript.Quit 1
result = sh.Run(Chr(34) & exe & Chr(34) & " " & Chr(34) & base & "\app.pyw" & Chr(34) & " --stop", 0, True)

If result <> 0 Then MsgBox "Bridge did not confirm shutdown. See %LOCALAPPDATA%\IntrovertCafeSpotify\bridge-stop.log.", 48, "D.I.C.K"
