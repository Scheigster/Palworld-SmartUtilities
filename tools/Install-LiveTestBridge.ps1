param(
    [Parameter(Mandatory)][string]$UE4SSRoot
)

$ErrorActionPreference = 'Stop'
$lib = if ($env:SLIB_ROOT) { $env:SLIB_ROOT } else { Join-Path $PSScriptRoot '..\..\PalworldSLib' }
& (Join-Path $lib 'tools\Install-LiveTestBridge.ps1') -UE4SSRoot $UE4SSRoot -ModName SmartUtility
