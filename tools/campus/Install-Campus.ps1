# Install an assembled release and keep a restorable copy of each replaced path.
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../..')).Path
$public = Join-Path $root 'public'
$stage = Join-Path $root 'test-results/modular/release'
$backup = Join-Path $root ('test-results/before-' + (Get-Date -Format yyyyMMdd-HHmmss))
$parts = @('buildings','beaty','props','ground/cells','trees/cells','trees/mall.json','beds',
           'finishes/solar','finishes/baked-portal.bin','finishes/baked-lamps.bin',
           'finishes/field','finishes/ground-detail','finishes/street-lamps.json','finishes/lamp-depth.bin',
           'finishes/walls.json','finishes/gi.json','finishes/surface.json')

function Assert-CampusPath([string]$path) {
    $full = [IO.Path]::GetFullPath($path)
    if (!$full.StartsWith($root + [IO.Path]::DirectorySeparatorChar)) { throw "Outside workspace $full" }
    for ($p=$full; $p -ne $root; $p=Split-Path -Parent $p) {
        if ((Test-Path -LiteralPath $p) -and ((Get-Item -LiteralPath $p -Force).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw "Unexpected link $p"
        }
    }
    if (Test-Path -LiteralPath $full) {
        if ((Resolve-Path -LiteralPath $full).Path -ne $full) { throw "Unexpected target $full" }
    }
}
if (Test-Path -LiteralPath $backup) { throw "Backup already exists" }
foreach ($part in $parts) {
    foreach ($base in @($stage,$public,$backup)) { Assert-CampusPath (Join-Path $base $part) }
    if (!(Test-Path -LiteralPath (Join-Path $stage $part))) { throw "Missing staged asset $part" }
}
foreach ($part in $parts) {
    $source = Join-Path $stage $part
    $target = Join-Path $public $part
    $prior = Join-Path $backup $part
    if (Test-Path -LiteralPath $target) {
        New-Item -Path (Split-Path -Parent $prior) -ItemType Directory -Force | Out-Null
        Move-Item -LiteralPath $target -Destination $prior
    }
    Move-Item -LiteralPath $source -Destination $target
}
Write-Output "Installed campus assets. Previous files remain in $backup."
