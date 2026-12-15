[CmdletBinding()]
param(
    [string]$PalworldDir = "D:\SteamLibrary\steamapps\common\Palworld",
    [ValidatePattern('^[a-zA-Z0-9_-]+$')][string]$ModName = "SmartUtility",
    [switch]$PreserveConfig,
    [switch]$Link,
    [switch]$PalSchema
)

$ErrorActionPreference = "Stop"
$PalworldDir = [IO.Path]::GetFullPath($PalworldDir, $PWD.Path)
$mods = Join-Path $PalworldDir "Mods\NativeMods\UE4SS\Mods"
if (-not (Test-Path -LiteralPath $mods -PathType Container)) { throw "Missing UE4SS Mods directory: $mods" }
$schemaDir = Join-Path $mods "PalSchema"
if ($PalSchema -and -not (Test-Path -LiteralPath $schemaDir -PathType Container)) {
    throw "Install PalSchema before deploying its companion."
}

$modules = @(
    'combat', 'darn_menu', 'defaults', 'grapple_hold', 'hud_toast', 'i18n', 'inventory_layout',
    'inventory_ui', 'journal', 'json', 'log', 'menu_schema', 'mount_hud', 'pal_classifier',
    'palbox_input', 'palbox_picker', 'palbox_style', 'palbox_ui', 'resource_prompt', 'resource_scanner',
    'resource_selector', 'resource_target', 'resource_tracker', 'settings', 'slot_definitions',
    'pouch_input', 'pouch_inventory', 'pouch_session', 'pouch_transfer', 'pouch_ui', 'slot_manager', 'smart_spheres', 'sphere_adapter', 'sphere_prompt',
    'sphere_selector', 'sphere_tracker', 'state_store',
    'tool_slots', 'tool_store', 'tools', 'travel_stats', 'ue4ss_adapter',
    'ue4ss_read', 'unlock_policy', 'view_model', 'widgets'
)
$runtime = @('main.lua', 'config.lua', 'SmartUtility/Combat.dll', 'SmartUtility/MinHook-LICENSE.txt')
$runtime += $modules | ForEach-Object { "SmartUtility/$_.lua" }
$companion = @(
    'items/gear.json', 'raw/DT_ItemShop.json', 'translations/en/gear.json', 'translations/fr/gear.json',
    'resources/images/Ground.png', 'resources/images/Water.png', 'resources/images/Air.png', 'resources/images/Glider.png'
)

function Install-ModDirectory([string]$Source, [string]$Destination, [string[]]$Files) {
    foreach ($file in $Files) {
        if (-not (Test-Path -LiteralPath (Join-Path $Source $file) -PathType Leaf)) {
            throw "Missing distribution file: $Source/$file"
        }
    }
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
        foreach ($file in $Files) {
            $path = Join-Path $Destination $file
            if ($PreserveConfig -and $file -eq 'config.lua' -and (Test-Path -LiteralPath $path -PathType Leaf)) {
                continue
            }
            [IO.Directory]::CreateDirectory((Split-Path -Parent $path)) | Out-Null
            Copy-Item -LiteralPath (Join-Path $Source $file) -Destination $path -Force
        }
    }
    Write-Host "Deployed $Destination"
}

$target = Join-Path $mods $ModName
New-Item -ItemType Directory -Force -Path $target | Out-Null
Install-ModDirectory (Join-Path $PSScriptRoot "Scripts") (Join-Path $target "Scripts") $runtime
New-Item -ItemType File -Path (Join-Path $target "enabled.txt") -Force | Out-Null
if ($PalSchema) {
    $packs = Join-Path $schemaDir "mods"
    New-Item -ItemType Directory -Force -Path $packs | Out-Null
    Install-ModDirectory (Join-Path $PSScriptRoot "PalSchema\SmartUtility") (Join-Path $packs "SmartUtility") $companion
}
