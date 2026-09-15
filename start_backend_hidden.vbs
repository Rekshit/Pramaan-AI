Set WshShell = CreateObject("WScript.Shell")
WshShell.Run "cmd /c \"D:\Pramaan AI\start_backend.bat >> D:\Pramaan AI\backend.log 2>&1\"", 0, False
