Option Explicit
Dim fso, sh, base, exe, cmd, result
Set fso = CreateObject("Scripting.FileSystemObject")
Set sh = CreateObject("WScript.Shell")
base = fso.GetParentFolderName(WScript.ScriptFullName)
exe = base & "\.venv\Scripts\pythonw.exe"
If Not fso.FileExists(exe) Then WScript.Quit 1
cmd = Chr(34) & exe & Chr(34) & " " & Chr(34) & base & "\restart_bridge.py" & Chr(34)
If WScript.Arguments.Count > 0 Then
    If WScript.Arguments(0) = "--require-obs" Then cmd = cmd & " --require-obs"
End If
result = sh.Run(cmd, 0, True)
WScript.Quit result
