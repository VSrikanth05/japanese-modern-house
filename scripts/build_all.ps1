# Rebuilds the whole project. Overwrites japanese_modern_house.blend.
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot
$blender = if (Get-Command blender -ErrorAction SilentlyContinue) { 'blender' } else { (Get-ChildItem 'C:\Program Files\Blender Foundation\*\blender.exe' | Sort-Object FullName | Select-Object -Last 1).FullName }
$blend = Join-Path $root 'japanese_modern_house.blend'
$work = Join-Path ([IO.Path]::GetTempPath()) 'jmh_web'
function Step($a) { & $blender -b --factory-startup @a; if ($LASTEXITCODE) { throw "Blender step failed: $a" } }
if (-not (Test-Path (Join-Path $root 'assets\textures'))) { Step @('--python-exit-code', '1', '-P', "$PSScriptRoot\make_textures.py") }
Step @('--python-exit-code', '1', '-P', "$PSScriptRoot\build_architecture.py")
Step @($blend, '--python-exit-code', '1', '-P', "$PSScriptRoot\build_grounds.py")
Step @($blend, '--python-exit-code', '1', '-P', "$PSScriptRoot\assemble_interiors.py")
Step @($blend, '--python-exit-code', '1', '-P', "$PSScriptRoot\setup_lighting_and_walk.py")
python "$PSScriptRoot\check_walkable.py"; if ($LASTEXITCODE) { throw 'Walkability test failed' }
Step @($blend, '--python-exit-code', '1', '-P', "$PSScriptRoot\export_web.py", '--', $work, '32', '2048')
Push-Location "$PSScriptRoot\web"
try { if (-not (Test-Path node_modules)) { npm install --no-audit --no-fund }; node build.mjs $work; if ($LASTEXITCODE) { throw 'Web build failed' } } finally { Pop-Location }
