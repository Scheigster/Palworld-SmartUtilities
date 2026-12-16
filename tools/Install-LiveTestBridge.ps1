param(
    [Parameter(Mandatory)][string]$UE4SSRoot
)

$ErrorActionPreference = 'Stop'
$mods = if ($env:PALWORLD_MODS_ROOT) { $env:PALWORLD_MODS_ROOT } else { Join-Path $PSScriptRoot '..\..\PalworldMods' }
& (Join-Path $mods 'tools\live_test\Install-LiveTestBridge.ps1') -UE4SSRoot $UE4SSRoot -ModName SmartUtilities
