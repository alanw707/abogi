# Start the Abogi push-to-talk tray client on Windows.
#   powershell -ExecutionPolicy Bypass -File scripts\abogi-tray.ps1            # run here, in this window
#   powershell -ExecutionPolicy Bypass -File scripts\abogi-tray.ps1 -Install   # start now and at every sign-in
#   powershell -ExecutionPolicy Bypass -File scripts\abogi-tray.ps1 -Remove    # stop and forget
# Needs uv on Windows (winget install astral-sh.uv). The repo may live in WSL;
# Windows gets its own virtual environment so the WSL .venv is left alone.
# The tray restarts 30 seconds after a crash; Quit (in the tray menu) ends it
# until the next sign-in. Run it by hand once first: the first Azure sign-in
# shows a code in this window, which the hidden task cannot.
param([switch]$Install, [switch]$Remove)

$ErrorActionPreference = 'Stop'
$task = 'Abogi Tray'

if ($Remove) {
    Stop-ScheduledTask -TaskName $task -ErrorAction SilentlyContinue
    Unregister-ScheduledTask -TaskName $task -Confirm:$false
    "Removed the '$task' task."
    return
}

if ($Install) {
    $run = "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$PSCommandPath`""
    $action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument $run
    # At sign-in only, as the signed-in user: the tray needs the desktop, the
    # microphone and the notification area. No repeating trigger, so Quit stays quit.
    $user = "$env:USERDOMAIN\$env:USERNAME"
    $trigger = New-ScheduledTaskTrigger -AtLogOn -User $user
    $principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive
    $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
        -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit ([TimeSpan]::Zero)
    Register-ScheduledTask -TaskName $task -Action $action -Trigger $trigger -Principal $principal `
        -Settings $settings -Force | Out-Null
    Start-ScheduledTask -TaskName $task
    "Installed and started the '$task' task. It starts at every sign-in and restarts after a crash."
    return
}

$repo = Split-Path -Parent $PSScriptRoot
$env:UV_PROJECT_ENVIRONMENT = Join-Path $env:LOCALAPPDATA 'abogi\venv'
$env:UV_LINK_MODE = 'copy'  # hard links do not work across the WSL share
Set-Location $repo
$dir = Join-Path $env:LOCALAPPDATA 'abogi'
New-Item -ItemType Directory -Force $dir | Out-Null
$log = Join-Path $dir 'tray.log'

while ($true) {
    Add-Content -Encoding utf8 $log "$(Get-Date -Format s) Starting the tray."
    # Python 3.14: the wake word's onnxruntime has no 3.15 wheels yet. openwakeword is
    # added here, not in pyproject: its Linux-only tflite-runtime breaks the
    # cross-platform lock, and only this Windows client needs it.
    uv run --python 3.14 --extra tray --with "openwakeword>=0.6" --env-file .env python -m abogi.channels.tray
    $code = $LASTEXITCODE
    if ($code -eq 0) {
        Add-Content -Encoding utf8 $log "$(Get-Date -Format s) The tray was quit; not restarting."
        break
    }
    Add-Content -Encoding utf8 $log "$(Get-Date -Format s) The tray stopped (exit $code); starting again in 30 seconds."
    Start-Sleep -Seconds 30
}
