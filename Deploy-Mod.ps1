[CmdletBinding()]
param(
    [string]$PalworldDir = "D:\SteamLibrary\steamapps\common\Palworld",
    [string]$ModName = "UtilitySlots",
    [switch]$PreserveConfig
)

$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$sourceScripts = Join-Path $repoRoot "Scripts"
$ue4ssModsDir = Join-Path $PalworldDir "Mods\NativeMods\UE4SS\Mods"

if (-not (Test-Path $ue4ssModsDir)) {
    throw "UE4SS Mods directory not found: $ue4ssModsDir"
}

$targetModDir = Join-Path $ue4ssModsDir $ModName
$targetScripts = Join-Path $targetModDir "Scripts"
$targetConfig = Join-Path $targetScripts "config.lua"

$savedConfig = $null
if ($PreserveConfig -and (Test-Path $targetConfig)) {
    $savedConfig = Get-Content -Raw -Path $targetConfig
}

New-Item -ItemType Directory -Force -Path $targetScripts | Out-Null
Copy-Item -Path (Join-Path $sourceScripts "*") -Destination $targetScripts -Recurse -Force

if ($null -ne $savedConfig) {
    Set-Content -Path $targetConfig -Value $savedConfig -Encoding UTF8 -NoNewline
}

$enabledFile = Join-Path $targetModDir "enabled.txt"
if (-not (Test-Path $enabledFile)) {
    New-Item -ItemType File -Force -Path $enabledFile | Out-Null
}

Write-Host "Deployed $ModName -> $targetModDir"
