Option Explicit
Dim fso, sh, base, exe, spotify
Set fso = CreateObject("Scripting.FileSystemObject")
Set sh = CreateObject("WScript.Shell")
base = fso.GetParentFolderName(WScript.ScriptFullName)
exe = base & "\.venv\Scripts\pythonw.exe"
If Not fso.FileExists(exe) Then
    MsgBox "Run Install Extension.bat first.", 48, "D.I.C.K"
    WScript.Quit 1
End If
spotify = sh.ExpandEnvironmentStrings("%APPDATA%\Spotify\Spotify.exe")
If fso.FileExists(spotify) Then
    sh.Run Chr(34) & spotify & Chr(34), 1, False
Else
    sh.Run "explorer.exe spotify:", 1, False
End If
sh.Run Chr(34) & exe & Chr(34) & " " & Chr(34) & base & "\app.pyw" & Chr(34), 0, False
