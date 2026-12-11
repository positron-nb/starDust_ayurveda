# Keep the live demo's Cloudflare quick tunnel alive.
#
#   powershell -ExecutionPolicy Bypass -File scripts\tunnel_watchdog.ps1
#
# A quick tunnel cannot reconnect after a network drop or sleep: cloudflared keeps logging
# "Unauthorized: Tunnel not found" and the link is dead for good. Every 30 s this script checks the
# tunnel process, its log and the public /api/health. If the tunnel is dead, it starts a new one,
# writes the new URL to deploy/live_link.json and pushes only that file, so the Vercel demo's
# "live demo" button points at the new link within a minute. Start it after start_live_demo.ps1.
$ErrorActionPreference = "Continue"
$Root = Split-Path -Parent $PSScriptRoot
$Cf = "C:\Program Files (x86)\cloudflared\cloudflared.exe"
$Logs = Join-Path $Root "data\runtime\live_demo"
$PidFile = Join-Path $Logs "pids.json"
$LinkFile = Join-Path $Root "deploy\live_link.json"
$TunPidFile = Join-Path $Logs "tunnel.pid"
$UrlRe = "https://(?!api\.)[a-z0-9-]+\.trycloudflare\.com"

function Get-TunnelPid {
    if (Test-Path $TunPidFile) { return [int](Get-Content $TunPidFile) }
    $c = Get-Process cloudflared -ErrorAction SilentlyContinue | Select-Object -First 1   # the one start_live_demo.ps1 started
    if ($c) { return $c.Id }
}
function Test-Alive($url) {
    try { return (Invoke-RestMethod ($url.TrimEnd('/') + "/api/health") -TimeoutSec 15).api -eq "ok" } catch { return $false }
}

function Start-Tunnel {
    $old = Get-TunnelPid
    if ($old) { try { Stop-Process -Id $old -Force -ErrorAction Stop } catch {} }
    Get-Process cloudflared -ErrorAction SilentlyContinue | Stop-Process -Force
    Remove-Item "$Logs\tunnel.err.log", "$Logs\tunnel.out.log" -ErrorAction SilentlyContinue
    $tun = Start-Process $Cf -ArgumentList "tunnel --no-autoupdate --url http://127.0.0.1:8600" -PassThru -WindowStyle Hidden `
        -RedirectStandardOutput "$Logs\tunnel.out.log" -RedirectStandardError "$Logs\tunnel.err.log"
    Set-Content $TunPidFile $tun.Id
    $url = $null
    for ($i = 0; $i -lt 30 -and -not $url; $i++) {
        Start-Sleep 2
        $m = Select-String -Path "$Logs\tunnel.err.log" -Pattern $UrlRe -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($m) { $url = $m.Matches[0].Value }
    }
    $ok = $false
    # a brand-new trycloudflare name can take a minute to resolve; Windows also caches the failed lookups
    if ($url) { for ($i = 0; $i -lt 24 -and -not $ok; $i++) { Start-Sleep 5; ipconfig /flushdns | Out-Null; $ok = Test-Alive $url } }
    if (-not $ok) { "$(Get-Date -f HH:mm:ss) new tunnel not reachable (url=$url; Cloudflare may be rate-limiting); waiting 5 min"; Start-Sleep 300; return }
    $json = @{ url = $url; updated = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ") } | ConvertTo-Json -Compress
    [IO.File]::WriteAllText($LinkFile, $json + "`n")
    Push-Location $Root
    git add deploy/live_link.json
    git commit -m "Live demo link: $url" -- deploy/live_link.json | Out-Null
    git push -q origin pramaan-prototype 2>&1 | Out-Null
    Pop-Location
    "$(Get-Date -f HH:mm:ss) new tunnel: $url"
}

$fails = 0
"$(Get-Date -f HH:mm:ss) watchdog started"
while ($true) {
    $url = (Get-Content $LinkFile -Raw | ConvertFrom-Json).url
    $tp = Get-TunnelPid
    $procDead = -not ($tp -and (Get-Process -Id $tp -ErrorAction SilentlyContinue))
    $notFound = (Select-String -Path "$Logs\tunnel.err.log" -Pattern "Tunnel not found" -ErrorAction SilentlyContinue | Measure-Object).Count -ge 3
    if (Test-Alive $url) { $fails = 0 } else { $fails++ }
    if ($procDead -or $notFound -or $fails -ge 3) {
        "$(Get-Date -f HH:mm:ss) tunnel dead (process dead=$procDead, not-found=$notFound, failed checks=$fails); restarting"
        Start-Tunnel
        $fails = 0
    }
    Start-Sleep 30
}
