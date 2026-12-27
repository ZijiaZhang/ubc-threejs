# Offline re-import. Run from the website checkout with npm ci completed.
# Runtime textures, panorama skies and the optimized UE oak meshes are retained.
param(
    [string]$Campus,
    [string]$Source,
    [string]$Blender = "$env:ProgramFiles\Blender Foundation\Blender 4.5\blender.exe",
    [string]$Python
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../..')).Path
$projects = Split-Path -Parent $root
if (!$Campus) { $Campus = Join-Path $projects 'ubc-blender/UBC_Campus/Blender/Modular/Campus.blend' }
if (!$Source) { $Source = Join-Path $projects 'ubc-web-source' }
if (!$Python) { $Python = Join-Path $Source '.venv/Scripts/python.exe' }
$hedge = Join-Path $Source 'UBC_Campus/Scripts/Export_Boxwood.py'
foreach ($path in @($Campus,$hedge,$Python,$Blender)) {
    if (!(Test-Path -LiteralPath $path -PathType Leaf)) { throw "Missing input $path" }
}
function Invoke-CampusTool {
    param([string]$Program, [string[]]$Options)
    & $Program @Options
    if ($LASTEXITCODE) { throw "Failed: $Program $Options" }
}
$env:OPENBLAS_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
Push-Location $root
try {
    $temp = Join-Path $root 'test-results/modular'
    if (Test-Path -LiteralPath $temp) {
        $old = (Resolve-Path -LiteralPath $temp).Path
        $saved = Join-Path $root ('test-results/import-' + (Get-Date -Format yyyyMMdd-HHmmss))
        foreach ($p in @($old,(Split-Path -Parent $old))) {
            if ((Get-Item -LiteralPath $p -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Unexpected link $p" }
        }
        if ($temp -ne $old -or (Test-Path -LiteralPath $saved)) { throw "Unexpected import folder" }
        Move-Item -LiteralPath $old -Destination $saved
    }
    New-Item -ItemType Directory -Path "$temp/stage" -Force | Out-Null
    $start = @('-b','--factory-startup','--disable-autoexec')
    $script = @('--python-exit-code','1','-P')
    Invoke-CampusTool $Blender ($start + $script + @($hedge,'--',"$temp/body.bin"))
    foreach ($step in @(
        @('export_ground.py','--out','raw/ground'),
        @('export_buildings.py','--out','raw/buildings'),
        @('export_props.py','--output','props-cache'),
        @('vegetation.py','--output','raw/trees')
    )) {
        Invoke-CampusTool $Blender ($start + @($Campus) + $script +
            @("tools/campus/$($step[0])",'--',$step[1],"$temp/$($step[2])"))
    }
    $museum = Join-Path (Split-Path -Parent $Campus) '../Modules/BeatyInterior.blend'
    Invoke-CampusTool $Blender ($start + @($museum) + $script +
        @('tools/campus/export_beaty.py','--','--out',"$temp/stage/public/beaty",'--python',$Python))
    Invoke-CampusTool $Python @('-B','-u','tools/campus/pack_props.py')
    Invoke-CampusTool $Python @('-B','-u','tools/campus/lamps.py')
    Invoke-CampusTool $Python @('-B','-u','tools/campus/lamp_depth.py')
    Invoke-CampusTool $Python @('-B','-u','tools/campus/bake_light.py')
    Invoke-CampusTool $Python @('-B','-u','tools/campus/bake_receivers.py','--output',"$temp/stage/public/finishes/receivers")
    Invoke-CampusTool $Python @('-B','-u','tools/campus/ground_detail.py')
    Invoke-CampusTool $Python @('-B','-u','tools/campus/pack_ground_detail.py')
    Push-Location "$temp/stage"
    try {
        $tools = Join-Path $root 'tools'
        Invoke-CampusTool node @("$tools/pack-tiles.mjs",'../raw','--geometry-only')
        Invoke-CampusTool node @("$tools/pack-horizon.mjs")
        Invoke-CampusTool node @("$tools/lod/buildings.mjs",'--from','public','--out','../shells')
        Copy-Item -Path '../shells/*' -Destination 'public/buildings' -Recurse -Force
        Invoke-CampusTool node @("$tools/pack-terrain.mjs",'../raw/ground')
        Invoke-CampusTool node @("$tools/pack-lawn-edge.mjs")
        Invoke-CampusTool node @("$tools/pack-props.mjs")
        Invoke-CampusTool $Python @('-B',"$tools/campus/unit_paving.py",'public/props')
        Invoke-CampusTool node @("$tools/pack-plants.mjs",'../raw/trees')
        Invoke-CampusTool node @("$tools/campus/pack-beds.mjs",'../props-cache/garden.json')
        Invoke-CampusTool node @("$tools/check-hedge-swatches.mjs",'../props-cache')
        Invoke-CampusTool node @("$tools/pack-field.mjs",'../raw/finishes')
    } finally { Pop-Location }
    Invoke-CampusTool node @('tools/campus/assemble.mjs')
    Write-Output 'Staged. Run tools/campus/Install-Campus.ps1 to switch public/ to this export.'
} finally { Pop-Location }
