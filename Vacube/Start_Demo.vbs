Option Explicit
Dim shell, fs, root, python, local, q
Set shell = CreateObject("WScript.Shell")
Set fs = CreateObject("Scripting.FileSystemObject")
root = fs.GetParentFolderName(WScript.ScriptFullName)
local = shell.ExpandEnvironmentStrings("%LOCALAPPDATA%")
python = local & "\Vacube-venv\Scripts\pythonw.exe"
If Not fs.FileExists(python) Then python = local & "\QuEST-venv\Scripts\pythonw.exe"
If Not fs.FileExists(python) Then
    MsgBox "Run Setup_Windows.bat first.", 48, "Vacube"
    WScript.Quit 1
End If
shell.CurrentDirectory = root
q = Chr(34)
shell.Run q & python & q & " " & q & root & "\run_vacube.py" & q & " --demo", 0, False
