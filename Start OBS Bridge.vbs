Option Explicit
Dim fso, sh, base, exe
Set fso = CreateObject("Scripting.FileSystemObject")
Set sh = CreateObject("WScript.Shell")
base = fso.GetParentFolderName(WScript.ScriptFullName)
exe = base & "\.venv\Scripts\pythonw.exe"
If Not fso.FileExists(exe) Then WScript.Quit 1
sh.Run Chr(34) & exe & Chr(34) & " " & Chr(34) & base & "\app.pyw" & Chr(34) & " --require-obs", 0, False
