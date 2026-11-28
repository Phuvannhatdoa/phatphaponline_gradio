# start_silent.ps1 - Start Dao Anh servers hidden (no console windows).
# Usage (PowerShell):
#   .\start_silent.ps1 -Root "E:\...\Dai_Tang_Kinh\daoanh"
# Uses pythonw.exe (no console) + Start-Process -WindowStyle Hidden.
# Logs still go to *_local.log / *_local.err inside -Root.
# NOTE: keep this file ASCII-only (Windows PowerShell 5.1 reads BOM-less UTF-8 as ANSI).

param(
    [string]$Root = (Split-Path -Parent $MyInvocation.MyCommand.Path)
)

$ErrorActionPreference = 'Stop'
$pyw = 'C:\Python314\pythonw.exe'
if (-not (Test-Path $pyw)) { throw "pythonw not found: $pyw - edit `$pyw in this script." }
if (-not (Test-Path (Join-Path $Root 'app.py'))) { throw "app.py not found in $Root" }

$services = @(
    @{ Script = 'server.py';        Args = 'server.py';                 Log = 'server_local' },
    @{ Script = 'app.py';           Args = 'app.py';                    Log = 'app_local' },
    @{ Script = 'local_gateway.py'; Args = 'local_gateway.py';          Log = 'gateway_local' },
    # Dashboard lives in the parent folder (Dai_Tang_Kinh\dashboard), not in daoanh
    @{ Script = 'serve.py --port 8090'; Args = 'serve.py --port 8090'; Log = 'dashboard_local'; Dir = (Join-Path (Split-Path -Parent $Root) 'dashboard') }
)

# 1) Stop old python processes running these scripts
$names = $services | ForEach-Object { $_.Script }
Get-CimInstance Win32_Process -Filter "Name='python.exe' or Name='pythonw.exe'" | ForEach-Object {
    $cl = [string]$_.CommandLine
    foreach ($n in $names) {
        if ($cl -match [regex]::Escape($n)) {
            Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
            break
        }
    }
}
Start-Sleep -Seconds 1

# 2) Start hidden
foreach ($s in $services) {
    $out = Join-Path $Root ($s.Log + '.log')
    $err = Join-Path $Root ($s.Log + '.err')
    $dir = if ($s.Dir) { $s.Dir } else { $Root }
    Start-Process -FilePath $pyw -ArgumentList $s.Args -WorkingDirectory $dir `
        -WindowStyle Hidden -RedirectStandardOutput $out -RedirectStandardError $err | Out-Null
    Write-Host ("Started hidden: {0}" -f $s.Script)
}

Write-Host "Done. Ports: 5000 (app), 5001 (server), 8080 (gateway), 8090 (dashboard)."
