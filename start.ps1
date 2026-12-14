$dir = $PSScriptRoot
Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'pythonw.exe' -and $_.CommandLine -like "*$dir\server.py*" } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
Remove-Item "$dir\connect.txt" -ErrorAction SilentlyContinue
Start-Process pythonw -ArgumentList "`"$dir\server.py`""
foreach ($i in 1..60) { Start-Sleep -Milliseconds 500; if (Test-Path "$dir\connect.txt") { break } }
Start-Process notepad "`"$dir\connect.txt`""
