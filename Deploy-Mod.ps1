[CmdletBinding()]
param(
    [string]$PalworldDir = "D:\SteamLibrary\steamapps\common\Palworld",
    [ValidatePattern('^[a-zA-Z0-9_-]+$')][string]$ModName = "SmartUtility",
    [switch]$PreserveConfig,
    [switch]$Link,
    [switch]$PalSchema
)

$ErrorActionPreference = "Stop"
$mods = Join-Path $PalworldDir "Mods\NativeMods\UE4SS\Mods"
if (-not (Test-Path -LiteralPath $mods -PathType Container)) { throw "Missing UE4SS Mods directory: $mods" }
$schemaDir = Join-Path $mods "PalSchema"
if ($PalSchema -and -not (Test-Path -LiteralPath $schemaDir -PathType Container)) {
    throw "Install PalSchema before deploying its companion."
}

function Install-ModDirectory([string]$Source, [string]$Destination) {
    $existing = Get-Item -LiteralPath $Destination -Force -ErrorAction SilentlyContinue
    if ($existing -and ($existing.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        if ($Link -and $existing.LinkTarget -eq $Source) { return }
        $existing.Delete()
    } elseif ($existing -and $Link) {
        # Keep the original directory, including local edits, outside the mod loader's search path.
        $backup = Join-Path $PalworldDir ("SmartUtility-backup-" + [guid]::NewGuid())
        if (-not $existing.FullName.StartsWith([IO.Path]::GetFullPath($mods) + "\", [StringComparison]::OrdinalIgnoreCase)) {
            throw "Unexpected mod path: $Destination"
        }
        Move-Item -LiteralPath $existing.FullName -Destination $backup
        Write-Host "Previous copy backed up to $backup"
    }
    if ($Link) {
        New-Item -ItemType Junction -Path $Destination -Target $Source | Out-Null
    } else {
        New-Item -ItemType Directory -Force -Path $Destination | Out-Null
        foreach ($item in Get-ChildItem -LiteralPath $Source) {
            if ($PreserveConfig -and $item.Name -eq 'config.lua' -and (Test-Path -LiteralPath (Join-Path $Destination $item.Name))) {
                continue
            }
            Copy-Item -LiteralPath $item.FullName -Destination $Destination -Recurse -Force
        }
    }
    Write-Host "Deployed $Destination"
}

$target = Join-Path $mods $ModName
New-Item -ItemType Directory -Force -Path $target | Out-Null
Install-ModDirectory (Join-Path $PSScriptRoot "Scripts") (Join-Path $target "Scripts")
New-Item -ItemType File -Path (Join-Path $target "enabled.txt") -Force | Out-Null
if ($PalSchema) {
    $packs = Join-Path $schemaDir "mods"
    New-Item -ItemType Directory -Force -Path $packs | Out-Null
    Install-ModDirectory (Join-Path $PSScriptRoot "PalSchema\SmartUtility") (Join-Path $packs "SmartUtility")
}
