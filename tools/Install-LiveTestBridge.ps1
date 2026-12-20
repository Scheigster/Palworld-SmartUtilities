param(
    [Parameter(Mandatory)][string]$UE4SSRoot
)

$ErrorActionPreference = 'Stop'
$parent = (Get-Item $PSScriptRoot).Parent.Parent
$mods = if ($env:PALWORLD_MODS_ROOT) { $env:PALWORLD_MODS_ROOT }
        elseif ($parent.Name -eq 'MyMods') { $parent.Parent.FullName }
        elseif (Test-Path -LiteralPath "$parent/Palworld-Mods" -PathType Container) { Join-Path $parent.FullName 'Palworld-Mods' }
        else { Join-Path $parent.FullName 'PalworldMods' }
& (Join-Path $mods 'tools\live_test\Install-LiveTestBridge.ps1') -UE4SSRoot $UE4SSRoot -ModName SmartUtilities
