$key = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run"
$cmd = '"{0}" "{1}"' -f (Get-Command pythonw).Source, (Join-Path $PSScriptRoot "server.py")
Set-ItemProperty $key -Name ClaudePult -Value $cmd
(Get-ItemProperty $key).ClaudePult
