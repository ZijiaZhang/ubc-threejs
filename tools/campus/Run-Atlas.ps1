# Start or resume one bake. Publishing to the dedicated repo is opt-in.
param(
    [switch]$Publish,
    [int]$FollowProcessId,
    [string]$Python
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../..')).Path
$work = Join-Path $root 'test-results/atlas'
if (!$Python) { $Python = Join-Path (Split-Path -Parent $root) 'ubc-web-source/.venv/Scripts/python.exe' }
$env:OPENBLAS_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
$env:PYTHONUTF8 = '1'
New-Item -ItemType Directory -Force -Path $work | Out-Null
$lock = [IO.File]::Open((Join-Path $work 'run.lock'), 'OpenOrCreate', 'ReadWrite', 'None')
Push-Location $root
try {
    if ($FollowProcessId) {
        $job = Get-Process -Id $FollowProcessId
    } else {
        if (Test-Path -LiteralPath "$work/STOP") {throw "Remove the STOP marker in $work before resuming."}
        if (Test-Path -LiteralPath "$work/run.pid") {
            $previous = [int](Get-Content -LiteralPath "$work/run.pid" -Raw)
            $existing = Get-Process -Id $previous -ErrorAction SilentlyContinue
            if ($existing -and $existing.ProcessName -eq 'python') {throw 'A bake is already running.'}
        }
        $job = Start-Process -FilePath $Python -WorkingDirectory $root -PassThru -WindowStyle Hidden `
            -ArgumentList @('-B','-u','tools/campus/atlas_bake.py') `
            -RedirectStandardOutput "$work/bake.log" -RedirectStandardError "$work/bake.err"
        $job.PriorityClass='BelowNormal'
        $job.Id | Set-Content -LiteralPath "$work/run.pid"
    }
    $failures = 0
    $lastCount = -1
    while ($true) {
        $done = $job.HasExited
        if (Test-Path -LiteralPath "$work/STOP") {break}
        $count = 0
        if (Test-Path -LiteralPath "$work/progress.json") {
            $count = (Get-Content -LiteralPath "$work/progress.json" -Raw | ConvertFrom-Json).done
        }
        $more = $false
        if ($Publish -and $count -gt 0 -and ($count -ne $lastCount -or $done)) {
            try {
                $line = & $Python -B tools/campus/publish_lightmaps.py
                if ($LASTEXITCODE) {throw "Publication exited with $LASTEXITCODE"}
                $report = $line | ConvertFrom-Json
                Add-Content -LiteralPath "$work/publication.jsonl" -Value $line
                Write-Output "$(Get-Date -Format s) $line"
                if ($report.invalid.Count) {throw 'See publication.jsonl for rejected units'}
                $more = $report.more
                if (!$more) {$lastCount = $count}
                $failures = 0
            } catch {
                $failures++
                Write-Warning "$_"
                if ($failures -ge 6 -and $done) {throw}
                Start-Sleep -Seconds ([Math]::Min(900,30*[Math]::Pow(2,[Math]::Min(5,$failures))))
                continue
            }
        }
        if ($more) { Start-Sleep -Seconds 10; continue }
        if ($done) {
            $progress = Get-Content -LiteralPath "$work/progress.json" -Raw | ConvertFrom-Json
            if ($progress.errors.Count -or ($progress.done + $progress.empty) -ne $progress.total) {
                throw 'The bake stopped early. Check bake.err and progress.json.'
            }
            break
        }
        # Let the worker finish the batch, or recheck in three minutes.
        $null = $job.WaitForExit(180000)
    }
} finally {
    $lock.Dispose()
    Pop-Location
}
