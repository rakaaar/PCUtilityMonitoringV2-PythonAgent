param([Parameter(Mandatory=$true)][string]$ServerUrl,[Parameter(Mandatory=$true)][string]$Token,[int]$Interval=30)
$ErrorActionPreference='Stop'
$InstallDir="$env:ProgramData\PCUtilityMonitor"
New-Item -ItemType Directory -Force -Path $InstallDir | Out-Null
Copy-Item "$PSScriptRoot\..\agent.py" "$InstallDir\agent.py" -Force
py -3 -m venv "$InstallDir\.venv"
& "$InstallDir\.venv\Scripts\python.exe" -m pip install --upgrade pip
& "$InstallDir\.venv\Scripts\pip.exe" install -r "$PSScriptRoot\..\requirements.txt"
$envFile=@("MONITOR_SERVER=$ServerUrl","MONITOR_TOKEN=$Token","MONITOR_INTERVAL=$Interval") -join "`r`n"
Set-Content -Path "$InstallDir\agent.env" -Value $envFile -Encoding ASCII
$task='PCUtilityMonitorAgent'
$action="`"$InstallDir\.venv\Scripts\python.exe`" `"$InstallDir\agent.py`""
$runner="$InstallDir\run-agent.ps1"
@('$envLines=Get-Content "'+$InstallDir+'\agent.env'+'"; foreach($line in $envLines){$p=$line -split "=",2; [Environment]::SetEnvironmentVariable($p[0],$p[1])}; '+$action) | Set-Content $runner -Encoding UTF8
$act=New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$runner`""
$tr=New-ScheduledTaskTrigger -AtStartup
$pr=New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest
Register-ScheduledTask -TaskName $task -Action $act -Trigger $tr -Principal $pr -Force | Out-Null
Start-ScheduledTask -TaskName $task
Write-Host "Agent installed and started. Task: $task" -ForegroundColor Green
